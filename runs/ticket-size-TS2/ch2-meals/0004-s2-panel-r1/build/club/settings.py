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


WHOLE_NUMBERS = ("reminder_days", "reminder_hour", "guest_limit", "trip_length_days")
HOURS = ("late_window_hours", "empty_place_alert_hours", "claim_hours")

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
    "trip_length_days": 3,
}

# Food settings. What the club writes in config.json is laid over these, entry by entry.
FOOD_DEFAULTS = {
    "diet_fallbacks": {"vegetarian": ["vegan"], "vegan": []},
    "shopping_steps": {"g": 50, "ml": 50, "each": 1},
    "allergen_groups": {
        "nuts": ["peanut", "tree nut", "almond", "hazelnut", "walnut", "cashew", "pecan", "pistachio",
                 "brazil nut", "macadamia"],
        "peanut": ["groundnut"],
        "dairy": ["milk", "lactose", "cheese", "butter", "cream", "yoghurt", "yogurt"],
        "milk": ["dairy", "lactose", "cheese", "butter", "cream", "yoghurt", "yogurt"],
        "gluten": ["wheat", "barley", "rye", "oats"],
        "shellfish": ["crustacean", "mollusc", "prawn", "shrimp", "crab", "lobster", "mussel"],
        "soya": ["soy"],
    },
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
    trip_length_days: int
    diet_fallbacks: dict[str, list[str]]  # diet -> diets whose variant it may eat, best first
    shopping_steps: dict[str, float]  # unit -> pack step
    allergen_groups: dict[str, list[str]]  # word -> words it takes in

    @property
    def diets(self) -> list[str]:
        return ["none", *self.diet_fallbacks]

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
    given = _read_config_file(data_dir / "config.json")
    return ClubSettings(**_club_values(given), **_food_values(given))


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
    return values


def _food_values(given: dict) -> dict:
    values = {}
    for key, default in FOOD_DEFAULTS.items():
        own = given.get(key, {})
        if not isinstance(own, dict):
            raise StartupProblem(f"The setting {_spoken(key)} must be a JSON object.")
        values[key] = {**default, **own}
    return {"diet_fallbacks": _diet_fallbacks(values["diet_fallbacks"]),
            "shopping_steps": _shopping_steps(values["shopping_steps"]),
            "allergen_groups": _allergen_groups(values["allergen_groups"])}


def _words(value: object, problem: str) -> list[str]:
    """One word or a list of words."""
    words = [value] if isinstance(value, str) else value
    if not isinstance(words, list) or not all(isinstance(word, str) and word.strip() for word in words):
        raise StartupProblem(problem)
    return words


def _diet_fallbacks(given: dict) -> dict[str, list[str]]:
    problem = "Each entry in the diet fallbacks setting must name a diet or a list of diets."
    fallbacks = {}
    for diet, value in given.items():
        others = [] if value is None else _words(value, problem)
        fallbacks[diet.strip().lower()] = [other.strip().lower() for other in others]
    fallbacks.pop("none", None)
    for others in fallbacks.values():
        for other in others:
            if other != "none" and other not in fallbacks:
                raise StartupProblem(f"The diet fallbacks setting names {other}, which is not a diet it lists.")
    return fallbacks


def _shopping_steps(given: dict) -> dict[str, float]:
    for unit, step in given.items():
        if unit not in FOOD_DEFAULTS["shopping_steps"]:
            raise StartupProblem(f"The shopping steps setting has a unit we do not use: {unit}.")
        if not _is_number(step) or not 0 < step < float("inf"):
            raise StartupProblem("Each shopping step in the settings must be a number above zero.")
    return given


def _allergen_groups(given: dict) -> dict[str, list[str]]:
    from .food import allergen_word  # food's rules depend on these settings, so import late

    problem = "Each entry in the allergen groups setting must be a list of words."
    groups: dict[str, list[str]] = {}
    for name, value in given.items():
        groups.setdefault(allergen_word(name), []).extend(allergen_word(word) for word in _words(value, problem))
    return groups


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
