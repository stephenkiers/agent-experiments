"""The club's settings: its own values from `DATA_DIR/config.json` and the server's environment.

A broken config never falls back silently: `StartupProblem` carries one plain line and the
server exits before it listens.
"""

from __future__ import annotations

import copy
import json
import math
import os
from dataclasses import dataclass
from datetime import tzinfo
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class StartupProblem(Exception):
    """The server cannot start; the message is one plain line for the person starting it."""


WHOLE_NUMBERS = ("reminder_days", "reminder_hour", "guest_limit", "max_bunkmates")
HOURS = ("late_window_hours", "empty_place_alert_hours", "claim_hours", "meal_lock_hours")
UNITS = ("g", "ml", "each")
DIET_NONE = "none"

CLUB_DEFAULTS = {
    "club_name": "The walking club",
    "timezone": "Europe/London",
    "reminder_days": 2,
    "reminder_hour": 9,
    "late_window_hours": 24,
    "guest_limit": 1,
    "empty_place_alert_hours": 6,
    "claim_hours": 24,
    "club_contact": None,
    "max_bunkmates": 3,                 # most people one member may name as bunkmates
    "cabin_fill": "in_order",           # or "spread": how empty rooms are chosen
    "meal_lock_hours": 48,              # meals are fixed this long before the start
    "meal_kinds": ["breakfast", "lunch", "dinner", "snack"],
    "shopping_steps": {"g": 50, "ml": 50, "each": 1},   # shopping is rounded up to these packs
    "diet_fallbacks": {"vegetarian": "vegan", "vegan": None},  # diet -> the diet whose dish it may eat
    "currency_symbol": "£",
    "late_dropout_pays": True,          # someone who drops out in the late window still shares costs
}


@dataclass(frozen=True)
class ClubSettings:
    club_name: str
    timezone: str
    reminder_days: int
    reminder_hour: int
    late_window_hours: float
    guest_limit: int
    empty_place_alert_hours: float
    claim_hours: float
    club_contact: str | None
    max_bunkmates: int
    cabin_fill: str
    meal_lock_hours: float
    meal_kinds: list
    shopping_steps: dict
    diet_fallbacks: dict
    currency_symbol: str
    late_dropout_pays: bool

    @property
    def zone(self) -> tzinfo:
        return ZoneInfo(self.timezone)

    @property
    def diets(self) -> set[str]:
        """Every diet a member may choose: those with a fallback entry, and none."""
        return set(self.diet_fallbacks) | {DIET_NONE}


@dataclass(frozen=True)
class ServerSettings:
    port: int
    data_dir: Path
    organiser_email: str | None
    mail_sender: str | None
    header_login: bool
    import_file: Path | None
    cost_splitter: str | None
    settlement_planner: str | None


def read_server_settings(environ: dict[str, str]) -> ServerSettings:
    try:
        port = int(environ.get("PORT", "8000"))
    except ValueError:
        raise StartupProblem("The PORT setting must be a whole number.")
    mail_sender = environ.get("MAIL_SENDER") or None
    header_login = environ.get("AUTH", "").strip().lower() == "header"
    import_file = environ.get("IMPORT_FILE") or None
    return ServerSettings(
        port=port,
        data_dir=Path(environ.get("DATA_DIR", "data")),
        organiser_email=(environ.get("ORGANISER_EMAIL") or "").strip() or None,
        mail_sender=mail_sender,
        header_login=header_login,
        import_file=None if not import_file else Path(import_file),
        cost_splitter=environ.get("COST_SPLITTER") or None,
        settlement_planner=environ.get("SETTLEMENT_PLANNER") or None,
    )


def read_club_settings(data_dir: Path) -> ClubSettings:
    return ClubSettings(**_club_values(_read_config_file(data_dir / "config.json")))


def _read_config_file(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        values = json.loads(path.read_text())
    except (OSError, ValueError):
        raise StartupProblem(f"The club settings in {path} are not readable JSON.")
    if not isinstance(values, dict):
        raise StartupProblem(f"The club settings in {path} must be a JSON object.")
    return values


def _club_values(given: dict) -> dict:
    values = copy.deepcopy(CLUB_DEFAULTS)
    for key, value in given.items():
        if key not in values:
            continue
        if key == "shopping_steps" and isinstance(value, dict):
            value = {**CLUB_DEFAULTS["shopping_steps"], **value}  # any unit given overrides its own step only
        values[key] = value
    _check_types(values)
    return values


def _check_types(values: dict) -> None:
    if not isinstance(values["club_name"], str):
        raise StartupProblem("The club name in the settings must be text.")
    if values["club_contact"] is not None and not isinstance(values["club_contact"], str):
        raise StartupProblem("The club contact in the settings must be an email address.")
    for key in WHOLE_NUMBERS:
        if not _is_whole_number(values[key]) or values[key] < 0:
            raise StartupProblem(f"The setting {_spoken(key)} must be a whole number of zero or more.")
    for key in HOURS:
        if not _is_number(values[key]) or values[key] < 0:
            raise StartupProblem(f"The setting {_spoken(key)} must be a number of hours.")
    if values["reminder_hour"] > 23:
        raise StartupProblem("The reminder hour in the settings must be between 0 and 23.")
    _check_time_zone(values["timezone"])
    if values["cabin_fill"] not in ("in_order", "spread"):
        raise StartupProblem("The cabin fill setting must be in_order or spread.")
    _check_meal_kinds(values["meal_kinds"])
    _check_steps(values["shopping_steps"])
    _check_fallbacks(values["diet_fallbacks"])
    if not isinstance(values["currency_symbol"], str) or not values["currency_symbol"].strip():
        raise StartupProblem("The currency symbol in the settings must be text such as £.")
    if not isinstance(values["late_dropout_pays"], bool):
        raise StartupProblem("The late drop-out setting must be true or false.")


def _check_time_zone(name: object) -> None:
    if not isinstance(name, str) or not name:
        raise StartupProblem("The time zone in the settings must be a name such as Europe/London.")
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise StartupProblem(f"The time zone {name} in the settings is not one we know.")


def _check_meal_kinds(kinds: object) -> None:
    if not isinstance(kinds, list) or not kinds or any(not isinstance(k, str) or not k.strip() for k in kinds):
        raise StartupProblem("The meal kinds in the settings must be a list of names such as lunch.")


def _check_steps(steps: object) -> None:
    if not isinstance(steps, dict) or any(unit not in UNITS for unit in steps):
        raise StartupProblem("The shopping steps in the settings can only be given for g, ml or each.")
    for unit, step in steps.items():
        if not _is_number(step) or step <= 0:
            raise StartupProblem(f"The shopping step for {unit} in the settings must be above zero.")


def _check_fallbacks(fallbacks: object) -> None:
    if not isinstance(fallbacks, dict) or not fallbacks:
        raise StartupProblem("The diet fallbacks in the settings must be a list of diets and what each may eat.")
    for diet, fallback in fallbacks.items():
        if not diet.strip() or diet == DIET_NONE:
            raise StartupProblem("The diet fallbacks in the settings name a diet that cannot be used.")
        if fallback is not None and (not isinstance(fallback, str) or fallback not in fallbacks):
            raise StartupProblem(f"The diet {fallback} in the diet fallbacks is not one of the diets listed.")


def _is_whole_number(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _spoken(key: str) -> str:
    return key.replace("_", " ")


def ensure_folder(path: Path) -> None:
    try:
        os.makedirs(path, exist_ok=True)
    except OSError as problem:
        raise StartupProblem(f"The data folder {path} cannot be used: {problem.strerror}.")
