"""The rules treasurers can change (`DATA_DIR/settings.json`) and the category list."""

import json
import os

from . import notices
from .errors import invalid
from .members import active_treasurers
from .money import format_pounds, parse_pounds

DEFAULTS = {
    "receipt_from": "10.00",
    "second_approval_over": "100.00",
    "largest_claim": "500.00",
    "claim_window_days": 60,
    "mileage_rate": "0.45",
}
MUST_BE_ABOVE_ZERO = {"largest_claim", "mileage_rate"}

DEFAULT_CATEGORIES = [
    "Seeds and plants", "tools", "hall hire", "refreshments", "printing", "travel", "other",
]


def load_categories(path):
    """One category per line, in order. Read once, when the server starts."""
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        return list(DEFAULT_CATEGORIES)
    categories = list(dict.fromkeys(line.strip() for line in lines if line.strip()))
    return categories or list(DEFAULT_CATEGORIES)


class Settings:
    def __init__(self, path):
        self.path = path
        if not path.exists():
            self._save(DEFAULTS)

    def read(self):
        """The settings as written in the file, read afresh each time."""
        stored = json.loads(self.path.read_text(encoding="utf-8"))
        return {key: stored.get(key, default) for key, default in DEFAULTS.items()}

    def pence(self, key):
        return parse_pounds(self.read()[key])

    def _save(self, values):
        partial = self.path.with_suffix(".partial")
        partial.write_text(json.dumps(values, indent=2), encoding="utf-8")
        os.replace(partial, self.path)

    def change(self, app, actor, data):
        current = self.read()
        # Check everything before changing anything.
        new = {key: _check(key, data[key]) for key in DEFAULTS if key in data}
        changes = [(key, current[key], value) for key, value in new.items() if value != current[key]]
        if changes:
            for treasurer in active_treasurers(app.db):
                notices.settings_change(app.mailer, treasurer, changes, actor)
            current.update(new)
            self._save(current)
        return current


def _check(key, value):
    if key == "claim_window_days":
        if type(value) is not int or value < 0:
            raise invalid(key, "Give the claim window as a whole number of days, 0 or more.")
        return value
    pence = parse_pounds(value)
    if pence is None or len(value.strip().partition(".")[2]) != 2:
        raise invalid(key, f"Give {key} in pounds with two decimals, for example \"12.50\".")
    if pence == 0 and key in MUST_BE_ABOVE_ZERO:
        raise invalid(key, f"{key} must be more than zero.")
    return format_pounds(pence)
