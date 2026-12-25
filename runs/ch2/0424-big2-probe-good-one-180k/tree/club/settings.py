"""The club's settings: its own values from `DATA_DIR/config.json` and the server's environment.

A broken config never falls back silently: `StartupProblem` carries one plain line and the
server exits before it listens.
"""

from __future__ import annotations

import json
import os
import re
from decimal import Decimal
from dataclasses import dataclass, field
from datetime import tzinfo, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .money import whole_or_tenth_percent
from .meal_settings import MealSettings, read_meal_settings


class StartupProblem(Exception):
    """The server cannot start; the message is one plain line for the person starting it."""


WHOLE_NUMBERS = ("reminder_days", "reminder_hour", "guest_limit", "max_bunkmates")
HOURS = ("late_window_hours", "empty_place_alert_hours", "claim_hours", "signup_closes_hours")

CLUB_DEFAULTS = {
    "club_name": "The walking club",
    "timezone": "Europe/London",
    "reminder_days": 2,
    "reminder_hour": 9,
    "late_window_hours": 24,
    "guest_limit": 1,
    "empty_place_alert_hours": 6,
    "claim_hours": 24,
    "signup_closes_hours": 0,
    "club_contact": None,
    "max_bunkmates": 3,
    "cabin_fill": "in_order",
    "currency_symbol": "£",
    "late_dropout_pays": True,
    "late_dropout_percent": 100,
    "one_trip_at_a_time": False,
    "dropout_alert_days": None,
    "no_bed_alert": False,
    "signup_closes_day_before": False,
    "meal_answers_close_day_before": False,
    "trip_sheet_hour": None,
    "exchange_rates": {},
    "emergency_required": False,
    "mileage_rate": None,
    "joining_note_days": None,
    "missing_days": None,
    "kit_back_days": None,
    "leader_thanks_days": None,
    "fund_percent": None,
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
    signup_closes_hours: float
    club_contact: str | None
    currency_symbol: str
    late_dropout_pays: bool
    no_bed_alert: bool = False
    late_dropout_percent: int = 100
    one_trip_at_a_time: bool = False
    dropout_alert_days: int | None = None
    signup_closes_day_before: bool = False
    meal_answers_close_day_before: bool = False
    trip_sheet_hour: int | None = None
    emergency_required: bool = False
    mileage_rate: str | None = None    # the club's money for one mile, as text
    joining_note_days: int | None = None
    missing_days: int | None = None
    kit_back_days: int | None = None
    leader_thanks_days: int | None = None
    fund_percent: float | None = None    # the club fund's usual percent of a trip's costs
    exchange_rates: dict = field(default_factory=dict)   # currency -> rate as text
    max_bunkmates: int = 3
    cabin_fill: str = "in_order"
    meals: MealSettings = field(default_factory=MealSettings)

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
    cost_splitter: str | None = None
    settlement_planner: str | None = None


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
    try:
        given = _read_config_file(data_dir / "config.json")
        values = _club_values(given)
        meals = _meal_settings(given)
    except StartupProblem:
        raise
    return ClubSettings(**values, meals=meals)


def _meal_settings(given: dict) -> MealSettings:
    try:
        return read_meal_settings(given)
    except ValueError as problem:
        raise StartupProblem(str(problem))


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


def _check_types(values: dict) -> None:
    if not isinstance(values["club_name"], str):
        raise StartupProblem("The club name in the settings must be text.")
    if values["club_contact"] is not None and not isinstance(values["club_contact"], str):
        raise StartupProblem("The club contact in the settings must be an email address.")
    if not isinstance(values["currency_symbol"], str) or not values["currency_symbol"]:
        raise StartupProblem("The currency symbol in the settings must be text, such as £.")
    if not isinstance(values["emergency_required"], bool):
        raise StartupProblem("The emergency required setting must be true or false.")
    if not isinstance(values["no_bed_alert"], bool):
        raise StartupProblem("The no bed alert setting must be true or false.")
    if not isinstance(values["meal_answers_close_day_before"], bool):
        raise StartupProblem("The meal answers close day before setting must be true or false.")
    if not isinstance(values["signup_closes_day_before"], bool):
        raise StartupProblem("The sign-ups close day before setting must be true or false.")
    if not isinstance(values["late_dropout_pays"], bool):
        raise StartupProblem("The late drop-out setting must be true or false.")
    if not isinstance(values["one_trip_at_a_time"], bool):
        raise StartupProblem("The one trip at a time setting must be true or false.")
    if values["dropout_alert_days"] is not None and (
            not _is_whole_number(values["dropout_alert_days"]) or values["dropout_alert_days"] < 1):
        raise StartupProblem("The drop-out alert days setting must be a whole number of 1 or more, or null.")
    if not _is_whole_number(values["late_dropout_percent"]) or not 0 <= values["late_dropout_percent"] <= 100:
        raise StartupProblem("The late drop-out percent setting must be a whole number from 0 to 100.")
    for key in WHOLE_NUMBERS:
        if not _is_whole_number(values[key]) or values[key] < 0:
            raise StartupProblem(f"The setting {_spoken(key)} must be a whole number of zero or more.")
    for key in HOURS:
        if not _is_number(values[key]) or values[key] < 0:
            raise StartupProblem(f"The setting {_spoken(key)} must be a number of hours.")
    values["exchange_rates"] = _check_rates(values["exchange_rates"])
    rate = values["mileage_rate"]
    if rate is not None:
        if not _is_number(rate) or not rate > 0 or rate == float("inf"):
            raise StartupProblem("The mileage rate in the settings must be a number above 0, such as 0.45, or null.")
        values["mileage_rate"] = format(Decimal(repr(rate)), "f")
    if values["fund_percent"] is not None and whole_or_tenth_percent(values["fund_percent"]) is None:
        raise StartupProblem("The fund percent in the settings must be a number above 0 and up to 100 "
                             "with at most one figure after the point, or null.")
    days = values["joining_note_days"]
    if days is not None and (not _is_whole_number(days) or not 1 <= days <= 14):
        raise StartupProblem("The joining note days in the settings must be a whole number from 1 to 14, or null.")
    days = values["missing_days"]
    if days is not None and (not _is_whole_number(days) or not 1 <= days <= 30):
        raise StartupProblem("The missing days in the settings must be a whole number from 1 to 30, or null.")
    days = values["kit_back_days"]
    if days is not None and (not _is_whole_number(days) or not 1 <= days <= 60):
        raise StartupProblem("The kit back days in the settings must be a whole number from 1 to 60, or null.")
    days = values["leader_thanks_days"]
    if days is not None and (not _is_whole_number(days) or not 1 <= days <= 30):
        raise StartupProblem("The leader thanks days in the settings must be a whole number from 1 to 30, or null.")
    hour = values["trip_sheet_hour"]
    if hour is not None and (not _is_whole_number(hour) or not 0 <= hour <= 23):
        raise StartupProblem("The trip sheet hour in the settings must be a whole number from 0 to 23, or null.")
    if values["cabin_fill"] not in ("in_order", "spread"):
        raise StartupProblem("The cabin fill in the settings must be in_order or spread.")
    if values["reminder_hour"] > 23:
        raise StartupProblem("The reminder hour in the settings must be between 0 and 23.")
    _check_time_zone(values["timezone"])


def _check_rates(rates: object) -> dict:
    problem = "The exchange rates in the settings must be an object such as {\"KGS\": 0.0091}."
    if not isinstance(rates, dict):
        raise StartupProblem(problem)
    found = {}
    for currency, rate in rates.items():
        if not re.fullmatch(r"[A-Z]{3}", currency) or not _is_number(rate) or not rate > 0 or rate != rate \
                or rate == float("inf"):
            raise StartupProblem(problem)
        found[currency] = format(Decimal(repr(rate)), "f")
    return found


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
