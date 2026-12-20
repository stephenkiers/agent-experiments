"""DATA_DIR/config.json: the numbers the committee may want to change.

The file is read afresh whenever it is needed, so edits apply without a restart.
A mistake stops the server from starting; a mistake made while it is running is
noted in errors.log and the last good settings stay in use.
"""
import json
import os
from zoneinfo import ZoneInfo

from . import checks, errors

DEFAULTS = {
    "late_window_hours": 24,
    "claim_hours": 24,
    "signup_closes_hours": 0,
    "reminder_days": 2,
    "reminder_hour": 9,
    "timezone": "Europe/London",
    "club_contact": "",
}
_RANGES = {
    "late_window_hours": (0, 24 * 365),
    "claim_hours": (1, 24 * 365),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
}


class SettingsError(Exception):
    pass


def parse(text):
    try:
        given = json.loads(text)
    except ValueError as problem:
        raise SettingsError(f"config.json is not valid JSON: {problem}")
    if not isinstance(given, dict):
        raise SettingsError("config.json must be a JSON object, in { } brackets.")
    unknown = sorted(set(given) - set(DEFAULTS))
    if unknown:
        raise SettingsError(f"config.json has settings that don't exist: {', '.join(unknown)}")
    values = {**DEFAULTS, **given}
    for name, (low, high) in _RANGES.items():
        if type(values[name]) is not int or not low <= values[name] <= high:
            raise SettingsError(f"config.json: {name} must be a whole number from {low} to {high}.")
    closes = values["signup_closes_hours"]
    # Fractions are fine. The comparison also turns away NaN and Infinity, which json reads.
    if type(closes) not in (int, float) or not 0 <= closes < float("inf"):
        raise SettingsError("config.json: signup_closes_hours must be a number, 0 or more.")
    try:
        ZoneInfo(values["timezone"])
    except Exception:
        raise SettingsError(
            'config.json: timezone must be a zone name such as "Europe/London".')
    contact = values["club_contact"]
    if contact != "":
        values["club_contact"] = checks.clean_email(contact)
        if values["club_contact"] is None:
            raise SettingsError('config.json: club_contact must be one email address, or "".')
    return values


class Settings:
    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.path = os.path.join(data_dir, "config.json")
        if not os.path.exists(self.path):
            with open(self.path, "w", encoding="utf-8") as handle:
                json.dump(DEFAULTS, handle, indent=2)
                handle.write("\n")
        self._seen = self._read()
        self._values = parse(self._seen)  # raises at start-up if the file is wrong

    def _read(self):
        try:
            with open(self.path, encoding="utf-8-sig") as handle:
                return handle.read()
        except FileNotFoundError:
            return "{}"
        except (OSError, UnicodeDecodeError) as problem:
            return f"unreadable: {type(problem).__name__}"

    def current(self):
        text = self._read()
        if text != self._seen:
            self._seen = text
            try:
                self._values = parse(text)
            except SettingsError as problem:
                errors.record(self.data_dir, f"{problem} Keeping the previous settings.")
        return self._values
