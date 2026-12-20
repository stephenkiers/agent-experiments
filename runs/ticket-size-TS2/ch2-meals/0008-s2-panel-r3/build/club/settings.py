"""The club's settings: its own values from `DATA_DIR/config.json` and the server's environment.

A broken config never falls back silently: `StartupProblem` carries one plain line and the
server exits before it listens.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import tzinfo, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError



class StartupProblem(Exception):
    """The server cannot start; the message is one plain line for the person starting it."""


WHOLE_NUMBERS = ("reminder_days", "reminder_hour", "guest_limit")
HOURS = ("late_window_hours", "empty_place_alert_hours", "claim_hours", "meal_lock_hours")

# Diets the club always knows. The settings add more in `diets`, or by naming them in `diet_fallbacks`.
BUILT_IN_DIETS = ("none", "vegetarian", "vegan")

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
    "meal_lock_hours": 48,
    "diets": [],
    "diet_fallbacks": {"vegetarian": ["vegan"]},    # what a diet may eat if it has no variant of its own
    "shopping_steps": {"g": 50, "ml": 50, "each": 1},   # pack sizes that quantities are rounded up to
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
    meal_lock_hours: float
    diets: tuple[str, ...]
    diet_fallbacks: dict[str, tuple[str, ...]]
    shopping_steps: dict[str, float]

    @property
    def zone(self) -> tzinfo:
        return ZoneInfo(self.timezone)


@dataclass(frozen=True)
class ServerSettings:
    port: int
    data_dir: Path
    organiser_email: str | None
    mail_sender: str | None
    header_login: bool
    import_file: Path | None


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
    )


def read_club_settings(data_dir: Path) -> ClubSettings:
    try:
        values = _club_values(_read_config_file(data_dir / "config.json"))
    except StartupProblem:
        raise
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
    for key, value in given.items():
        if key in values:
            values[key] = value
    _check_types(values)
    _read_diets(values)
    _read_shopping_steps(values)
    return values


def _read_diets(values: dict) -> None:
    """Settings given for one diet are laid over the defaults, so adding a diet loses none."""
    extra, fallbacks = values["diets"], values["diet_fallbacks"]
    if not _is_names(extra):
        raise StartupProblem("The diets in the settings must be a list of names.")
    if not isinstance(fallbacks, dict) or not all(_is_names(others) for others in fallbacks.values()):
        raise StartupProblem("The diet fallbacks in the settings must give a list of diets for each diet.")
    merged = {}
    for diet, others in [*CLUB_DEFAULTS["diet_fallbacks"].items(), *fallbacks.items()]:
        merged[diet.strip().lower()] = tuple(other.strip().lower() for other in others)
    named = [*BUILT_IN_DIETS, *(name.strip().lower() for name in extra), *merged]
    named += [other for others in merged.values() for other in others]
    values["diets"] = tuple(dict.fromkeys(named))
    values["diet_fallbacks"] = merged


def _read_shopping_steps(values: dict) -> None:
    given = values["shopping_steps"]
    defaults = CLUB_DEFAULTS["shopping_steps"]
    if not isinstance(given, dict) or not all(
            unit in defaults and _is_number(step) and 0 < step < float("inf") for unit, step in given.items()):
        raise StartupProblem("The shopping steps in the settings must be numbers above zero for g, ml or each.")
    values["shopping_steps"] = {**defaults, **given}


def _is_names(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(name, str) and name.strip() for name in value)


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
