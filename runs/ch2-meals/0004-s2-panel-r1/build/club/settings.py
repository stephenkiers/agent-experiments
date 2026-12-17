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
    "meal_lock_hours": 24,
    "meal_kinds": ["breakfast", "lunch", "dinner", "snack"],
    "diet_fallbacks": {"vegetarian": "vegan", "vegan": None},
    "shopping_steps": {"g": 50, "ml": 50, "each": 1},
    "allergy_synonyms": {"milk": ["dairy"], "peanut": ["groundnut"],
                         "nut": ["peanut", "almond", "walnut", "hazelnut", "cashew", "pecan", "pistachio"]},
}
# Settings where the club's entries are added to ours and need not repeat them.
ADDED_TO_DEFAULTS = ("diet_fallbacks", "shopping_steps", "allergy_synonyms")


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
    meal_kinds: list[str]
    diet_fallbacks: dict[str, str | None]
    shopping_steps: dict[str, float]
    allergy_synonyms: dict[str, list[str]]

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
        if key in ADDED_TO_DEFAULTS:
            if not isinstance(value, dict):
                raise StartupProblem(f"The setting {_spoken(key)} must be a JSON object.")
            values[key] = {**values[key], **value}
        elif key in values:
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
    _check_food(values)


def _check_food(values: dict) -> None:
    if not _is_word_list(values["meal_kinds"]) or not values["meal_kinds"]:
        raise StartupProblem("The setting meal kinds must be a list of words such as [\"lunch\", \"dinner\"].")
    fallbacks = values["diet_fallbacks"]
    for diet, other in fallbacks.items():
        if not diet.strip() or diet == "none" or not (other is None or isinstance(other, str) and other in fallbacks):
            raise StartupProblem(f"The setting diet fallbacks has a bad entry for {diet!r}: "
                                 "give another listed diet, or null.")
    for unit, step in values["shopping_steps"].items():
        if unit not in ("g", "ml", "each") or not _is_number(step) or not 0 < step < float("inf"):
            raise StartupProblem("The setting shopping steps must give a number above zero for g, ml or each.")
    if not all(_is_word_list(words) for words in values["allergy_synonyms"].values()):
        raise StartupProblem("The setting allergy synonyms must give a list of words for each allergy.")


def _is_word_list(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(word, str) and word.strip() for word in value)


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
