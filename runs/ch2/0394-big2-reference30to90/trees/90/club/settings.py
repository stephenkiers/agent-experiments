"""The club's settings: its own values from `DATA_DIR/config.json` and the server's environment.

A broken config never falls back silently: `StartupProblem` carries one plain line and the
server exits before it listens.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from datetime import tzinfo, timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .meal_settings import MealSettings, read_meal_settings


class StartupProblem(Exception):
    """The server cannot start; the message is one plain line for the person starting it."""


WHOLE_NUMBERS = ("reminder_days", "reminder_hour", "guest_limit", "max_bunkmates")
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
    "max_bunkmates": 3,
    "cabin_fill": "in_order",
    "currency_symbol": "£",
    "late_dropout_pays": True,
    "late_dropout_percent": 100,
    "signup_closes_hours": 0,
    "no_bed_alert": False,
    "signup_closes_day_before": False,
    "trip_sheet_hour": None,
    "exchange_rates": {},
    "emergency_required": False,
    "mileage_rate": None,
    "joining_note_days": None,
    "missing_days": None,
    "dropout_alert_days": None,
    "one_trip_at_a_time": False,
    "fund_percent": None,
    "kit_back_days": None,
    "leader_thanks_days": None,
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
    currency_symbol: str
    late_dropout_pays: bool
    late_dropout_percent: int = 100
    max_bunkmates: int = 3
    cabin_fill: str = "in_order"
    meals: MealSettings = field(default_factory=MealSettings)
    signup_closes_hours: float = 0
    no_bed_alert: bool = False
    signup_closes_day_before: bool = False
    trip_sheet_hour: int | None = None
    exchange_rates: dict[str, str] = field(default_factory=dict)  # currency -> rate as text
    emergency_required: bool = False
    joining_note_days: int | None = None  # days before the trip the joining note goes; None: none
    dropout_alert_days: int | None = None  # days before the trip when drop-outs are told to its contacts; None: never
    missing_days: int | None = None  # days before the trip when what is missing is asked for; None: never
    one_trip_at_a_time: bool = False  # nobody goes on two trips that share a day
    mileage_rate: str | None = None  # what a mile costs, written out in full; None: the club has none
    fund_percent: int | float | None = None  # the club fund's percent of a trip's costs; None: none
    leader_thanks_days: int | None = None  # days after a trip's last day when its leader is thanked; None: never
    kit_back_days: int | None = None  # days after a trip's last day when kit still out is asked for; None: never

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
    if not isinstance(values["late_dropout_pays"], bool):
        raise StartupProblem("The late drop-out setting must be true or false.")
    percent = values["late_dropout_percent"]
    if not _is_whole_number(percent) or not 0 <= percent <= 100:
        raise StartupProblem("The late drop-out percent in the settings must be a whole number from 0 to 100.")
    if not isinstance(values["no_bed_alert"], bool):
        raise StartupProblem("The no bed alert setting must be true or false.")
    if not isinstance(values["signup_closes_day_before"], bool):
        raise StartupProblem("The setting signup closes day before must be true or false.")
    if not isinstance(values["one_trip_at_a_time"], bool):
        raise StartupProblem("The setting one trip at a time must be true or false.")
    if not isinstance(values["emergency_required"], bool):
        raise StartupProblem("The setting emergency required must be true or false.")
    for key in WHOLE_NUMBERS:
        if not _is_whole_number(values[key]) or values[key] < 0:
            raise StartupProblem(f"The setting {_spoken(key)} must be a whole number of zero or more.")
    for key in HOURS:
        if not _is_number(values[key]) or values[key] < 0:
            raise StartupProblem(f"The setting {_spoken(key)} must be a number of hours.")
    closes = values["signup_closes_hours"]
    if not _is_number(closes) or not 0 <= closes < float("inf"):  # NaN fails this too
        raise StartupProblem("The setting signup closes hours must be a number of hours, 0 or more.")
    if values["cabin_fill"] not in ("in_order", "spread"):
        raise StartupProblem("The cabin fill in the settings must be in_order or spread.")
    if values["reminder_hour"] > 23:
        raise StartupProblem("The reminder hour in the settings must be between 0 and 23.")
    hour = values["trip_sheet_hour"]
    if hour is not None and not (_is_whole_number(hour) and 0 <= hour <= 23):
        raise StartupProblem("The trip sheet hour in the settings must be a whole number from 0 to 23, or null.")
    days = values["joining_note_days"]
    if days is not None and not (_is_whole_number(days) and 1 <= days <= 14):
        raise StartupProblem("The joining note days in the settings must be a whole number from 1 to 14, or null.")
    missing = values["missing_days"]
    if missing is not None and not (_is_whole_number(missing) and 1 <= missing <= 30):
        raise StartupProblem("The missing days in the settings must be a whole number from 1 to 30, or null.")
    alert_days = values["dropout_alert_days"]
    if alert_days is not None and not (_is_whole_number(alert_days) and alert_days >= 1):
        raise StartupProblem("The dropout alert days in the settings must be a whole number of 1 or more, or null.")
    back = values["kit_back_days"]
    if back is not None and not (_is_whole_number(back) and 1 <= back <= 60):
        raise StartupProblem("The kit back days in the settings must be a whole number from 1 to 60, or null.")
    thanks = values["leader_thanks_days"]
    if thanks is not None and not (_is_whole_number(thanks) and 1 <= thanks <= 30):
        raise StartupProblem("The leader thanks days in the settings must be a whole number from 1 to 30, or null.")
    _check_time_zone(values["timezone"])
    values["exchange_rates"] = _exchange_rates(values["exchange_rates"])
    values["mileage_rate"] = _mileage_rate(values["mileage_rate"])
    fund = values["fund_percent"]
    if fund is not None and not is_fund_percent(fund):
        raise StartupProblem("The fund percent in the settings must be a number above 0 and up to 100, with at most one figure after the point, or null.")


def is_fund_percent(value: object) -> bool:
    """A number above 0 and up to 100 with at most one figure after the point."""
    if not _is_number(value):
        return False
    try:
        exact = Decimal(repr(value))
        return exact.is_finite() and 0 < exact <= 100 and exact.as_tuple().exponent >= -1
    except ArithmeticError:
        return False


def _mileage_rate(given: object) -> str | None:
    if given is None:
        return None
    if not _is_number(given) or not 0 < given < float("inf"):  # NaN fails this too
        raise StartupProblem("The mileage rate in the settings must be a number above 0, or null.")
    return format(Decimal(repr(given)), "f")


def _exchange_rates(given: object) -> dict[str, str]:
    """The rates written out in full as text, as a cost keeps them."""
    if not isinstance(given, dict) or not all(
            re.fullmatch(r"[A-Z]{3}", currency) and _is_number(rate) and 0 < rate < float("inf")  # not NaN
            for currency, rate in given.items()):
        raise StartupProblem("The exchange rates in the settings must give each currency, such as KGS, "
                             "a number above 0.")
    return {currency: format(Decimal(repr(rate)), "f") for currency, rate in given.items()}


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
