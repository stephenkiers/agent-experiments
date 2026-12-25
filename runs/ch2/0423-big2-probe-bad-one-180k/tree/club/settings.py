"""The club's settings: its own values from `DATA_DIR/config.json` and the server's environment.

A broken config never falls back silently: `StartupProblem` carries one plain line and the
server exits before it listens.
"""

from __future__ import annotations

import json
import math
import os
import re
from dataclasses import dataclass, field
from decimal import Decimal
from datetime import tzinfo, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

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
    "club_contact": None,
    "max_bunkmates": 3,
    "cabin_fill": "in_order",
    "currency_symbol": "£",
    "late_dropout_pays": True,
    "late_dropout_percent": 100,
    "no_bed_alert": False,
    "signup_closes_day_before": False,
    "signup_closes_hours": 0,
    "trip_sheet_hour": None,
    "exchange_rates": {},
    "emergency_required": False,
    "one_trip_at_a_time": False,
    "dropout_alert_days": None,
    "mileage_rate": None,
    "joining_note_days": None,
    "fund_percent": None,
    "missing_days": None,
    "kit_back_days": None,
    "leader_thanks_days": None,
}


# How a day and a row are written on the printed sheets.
DAY_WORDS = ("Monday Tuesday Wednesday Thursday Friday Saturday Sunday",
             "January February March April May June July August September October November December")
ROW_SHAPES = {"one": "%s", "pair": "%s %.1s.", "sum": "%s%d.%02d"}

# Columns of the tables in the yearly report.
REPORT_COLUMNS = {
    "a": "id email name phone organiser active",
    "b": "id title starts_at places created_by contacts cancelled going waiting offer reminded "
         "empty_place_alert_sent reminder_round_done hut",
    "c": "member_id guest_name",
    "d": "id description amount_pence paid_by entered_by at",
    "e": "costs log late_drops next_cost_id settled",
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
    no_bed_alert: bool = False
    late_dropout_percent: int = 100                      # the part of a usual share a late drop-out owes
    signup_closes_day_before: bool = False
    signup_closes_hours: float = 0
    trip_sheet_hour: int | None = None
    emergency_required: bool = False
    dropout_alert_days: int | None = None                # tell the contacts of drop-outs in the last days
    one_trip_at_a_time: bool = False                     # nobody goes on two trips that share a day
    joining_note_days: int | None = None                 # days before a trip that the joining note is sent
    mileage_rate: int | float | None = None             # what a mile costs, in the club's money
    missing_days: int | None = None                      # days before a trip that missing details are asked for
    kit_back_days: int | None = None                     # days after a trip that kit still out is asked for
    leader_thanks_days: int | None = None                # days after a trip that its leader is thanked
    fund_percent: int | float | None = None             # the club fund's share of a trip's costs
    exchange_rates: dict = field(default_factory=dict)   # currency -> what one unit is worth, as text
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
    if not isinstance(values["late_dropout_pays"], bool):
        raise StartupProblem("The late drop-out setting must be true or false.")
    percent = values["late_dropout_percent"]
    if not _is_whole_number(percent) or not 0 <= percent <= 100:
        raise StartupProblem("The late drop-out percent in the settings must be a whole number from 0 to 100.")
    if not isinstance(values["no_bed_alert"], bool):
        raise StartupProblem("The no bed alert setting must be true or false.")
    if not isinstance(values["emergency_required"], bool):
        raise StartupProblem("The emergency contact setting must be true or false.")
    if not isinstance(values["one_trip_at_a_time"], bool):
        raise StartupProblem("The one trip at a time setting must be true or false.")
    alert = values["dropout_alert_days"]
    if alert is not None and (not _is_whole_number(alert) or alert < 1):
        raise StartupProblem("The drop-out alert days in the settings must be a whole number of 1 or more, or null.")
    days = values["joining_note_days"]
    if days is not None and (not _is_whole_number(days) or not 1 <= days <= 14):
        raise StartupProblem("The joining note days in the settings must be a whole number from 1 to 14, or null.")
    rate = values["mileage_rate"]
    if rate is not None and (not _is_number(rate) or rate <= 0):
        raise StartupProblem("The mileage rate in the settings must be a number above 0, or null.")
    chase = values["missing_days"]
    if chase is not None and (not _is_whole_number(chase) or not 1 <= chase <= 30):
        raise StartupProblem("The missing days in the settings must be a whole number from 1 to 30, or null.")
    back = values["kit_back_days"]
    if back is not None and (not _is_whole_number(back) or not 1 <= back <= 60):
        raise StartupProblem("The kit back days in the settings must be a whole number from 1 to 60, or null.")
    thanks = values["leader_thanks_days"]
    if thanks is not None and (not _is_whole_number(thanks) or not 1 <= thanks <= 30):
        raise StartupProblem("The leader thanks days in the settings must be a whole number from 1 to 30, or null.")
    fund = values["fund_percent"]
    if fund is not None and not good_percent(fund):
        raise StartupProblem("The fund percent in the settings must be a number above 0 and up to 100 "
                             "with at most one figure after the point, or null.")
    if not isinstance(values["signup_closes_day_before"], bool):
        raise StartupProblem("The setting that closes sign-ups the day before must be true or false.")
    for key in WHOLE_NUMBERS:
        if not _is_whole_number(values[key]) or values[key] < 0:
            raise StartupProblem(f"The setting {_spoken(key)} must be a whole number of zero or more.")
    for key in HOURS:
        if not _is_number(values[key]) or values[key] < 0:
            raise StartupProblem(f"The setting {_spoken(key)} must be a number of hours.")
    if values["cabin_fill"] not in ("in_order", "spread"):
        raise StartupProblem("The cabin fill in the settings must be in_order or spread.")
    sheet_hour = values["trip_sheet_hour"]
    if sheet_hour is not None and (not _is_whole_number(sheet_hour) or not 0 <= sheet_hour <= 23):
        raise StartupProblem("The trip sheet hour in the settings must be a whole number from 0 to 23, or null.")
    values["exchange_rates"] = _read_rates(values["exchange_rates"])
    if values["reminder_hour"] > 23:
        raise StartupProblem("The reminder hour in the settings must be between 0 and 23.")
    _check_time_zone(values["timezone"])


def _read_rates(given: object) -> dict:
    message = ("The exchange rates in the settings must give each currency, three capital letters, "
               "a number above 0.")
    if not isinstance(given, dict):
        raise StartupProblem(message)
    rates = {}
    for currency, rate in given.items():
        if (not isinstance(currency, str) or not re.fullmatch(r"[A-Z]{3}", currency) or isinstance(rate, bool)
                or not isinstance(rate, (int, float)) or not math.isfinite(rate) or rate <= 0):
            raise StartupProblem(message)
        rates[currency] = format(Decimal(repr(rate)), "f")
    return rates


def _check_time_zone(name: object) -> None:
    if not isinstance(name, str) or not name:
        raise StartupProblem("The time zone in the settings must be a name such as Europe/London.")
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise StartupProblem(f"The time zone {name} in the settings is not one we know.")


def _is_whole_number(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def good_percent(value: object) -> bool:
    """A number above 0 and up to 100 with at most one figure after the point."""
    if not _is_number(value):
        return False
    shown = Decimal(str(value))
    return 0 < shown <= 100 and shown.as_tuple().exponent >= -1


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _spoken(key: str) -> str:
    return key.replace("_", " ")


def ensure_folder(path: Path) -> None:
    try:
        os.makedirs(path, exist_ok=True)
    except OSError as problem:
        raise StartupProblem(f"The data folder {path} cannot be used: {problem.strerror}.")
