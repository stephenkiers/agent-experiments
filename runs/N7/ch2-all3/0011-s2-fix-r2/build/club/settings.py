"""The club's settings: its own values from `DATA_DIR/config.json` and the server's environment.

A broken config never falls back silently: `StartupProblem` carries one plain line and the
server exits before it listens.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import tzinfo
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class StartupProblem(Exception):
    """The server cannot start; the message is one plain line for the person starting it."""


WHOLE_NUMBERS = ("reminder_days", "reminder_hour", "guest_limit", "max_bunkmates")
HOURS = ("late_window_hours", "empty_place_alert_hours", "claim_hours", "meal_lock_hours")
FILL_MODES = ("in_order", "spread")
SHOPPING_UNITS = ("g", "ml", "each")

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
    # huts, meals and costs
    "max_bunkmates": 3,
    "cabin_fill": "in_order",
    "late_dropout_pays": True,
    "currency_symbol": "£",
    "meal_lock_hours": 48,
    "meal_kinds": ["breakfast", "lunch", "dinner", "snack"],
    "shopping_steps": {"g": 50, "ml": 50, "each": 1},
    "diet_fallbacks": {"vegetarian": "vegan", "vegan": None},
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
    late_dropout_pays: bool
    currency_symbol: str
    meal_lock_hours: float
    meal_kinds: list[str]
    shopping_steps: dict[str, float]
    diet_fallbacks: dict[str, str | None]

    @property
    def zone(self) -> tzinfo:
        return ZoneInfo(self.timezone)

    def known_diets(self) -> set[str]:
        """'none', plus every diet named in `diet_fallbacks`, and what they fall back to."""
        names = {"none"} | set(self.diet_fallbacks)
        names |= {fallback for fallback in self.diet_fallbacks.values() if fallback}
        return names


@dataclass(frozen=True)
class ServerSettings:
    port: int
    data_dir: Path
    organiser_email: str | None
    mail_sender: str | None
    header_login: bool
    import_file: Path | None
    settlement_planner: str | None = None
    cost_splitter: str | None = None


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
        settlement_planner=environ.get("SETTLEMENT_PLANNER") or None,
        cost_splitter=environ.get("COST_SPLITTER") or None,
    )


def read_club_settings(data_dir: Path) -> ClubSettings:
    values = _club_values(_read_config_file(data_dir / "config.json"))
    return ClubSettings(**values)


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
    values = dict(CLUB_DEFAULTS)
    values["shopping_steps"] = dict(CLUB_DEFAULTS["shopping_steps"])
    for key, value in given.items():
        if key in values:
            values[key] = value
    if "shopping_steps" in given:  # partly overridable: the units given replace the defaults
        if not isinstance(given["shopping_steps"], dict):
            raise StartupProblem("The shopping steps in the settings must be an object of units to amounts.")
        values["shopping_steps"] = {**CLUB_DEFAULTS["shopping_steps"], **given["shopping_steps"]}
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
    _check_cabin_fill(values["cabin_fill"])
    if not isinstance(values["late_dropout_pays"], bool):
        raise StartupProblem("The setting late dropout pays must be true or false.")
    if not isinstance(values["currency_symbol"], str) or not values["currency_symbol"]:
        raise StartupProblem("The currency symbol in the settings must be text, such as £.")
    _check_meal_kinds(values["meal_kinds"])
    _check_shopping_steps(values["shopping_steps"])
    _check_diet_fallbacks(values["diet_fallbacks"])


def _check_cabin_fill(value: object) -> None:
    if not isinstance(value, str) or value not in FILL_MODES:
        raise StartupProblem("The cabin fill setting must be in_order or spread.")


def _check_meal_kinds(value: object) -> None:
    if (not isinstance(value, list) or not value
            or any(not isinstance(kind, str) or not kind.strip() for kind in value)):
        raise StartupProblem("The meal kinds in the settings must be a non-empty list of words.")


def _check_shopping_steps(steps: object) -> None:
    if not isinstance(steps, dict):
        raise StartupProblem("The shopping steps in the settings must be an object of units to amounts.")
    for unit, step in steps.items():
        if unit not in SHOPPING_UNITS:
            raise StartupProblem(f"The shopping step unit {unit} is not one we know: use g, ml or each.")
        if not _is_number(step) or step <= 0:
            raise StartupProblem(f"The shopping step for {unit} must be a number above zero.")


def _check_diet_fallbacks(fallbacks: object) -> None:
    if not isinstance(fallbacks, dict):
        raise StartupProblem("The diet fallbacks in the settings must be an object of diets to diets.")
    for diet, fallback in fallbacks.items():
        if not isinstance(diet, str) or not diet or diet == "none":
            raise StartupProblem("A diet in the diet fallbacks settings must be a name other than none.")
        if fallback is not None and (not isinstance(fallback, str) or not fallback or fallback == "none"):
            raise StartupProblem(f"The fallback for {diet} must be another diet name, or null.")


def _check_time_zone(name: object) -> None:
    if not isinstance(name, str) or not name:
        raise StartupProblem("The time zone in the settings must be a name such as Europe/London.")
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise StartupProblem(f"The time zone {name} in the settings is not one we know.")


def _is_whole_number(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _spoken(key: str) -> str:
    return key.replace("_", " ")


def ensure_folder(path: Path) -> None:
    try:
        os.makedirs(path, exist_ok=True)
    except OSError as problem:
        raise StartupProblem(f"The data folder {path} cannot be used: {problem.strerror}.")
