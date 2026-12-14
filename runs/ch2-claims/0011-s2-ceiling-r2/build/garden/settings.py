"""The limits the committee votes on, changeable by a treasurer."""

from . import money
from .errors import Refusal

# name -> (starting value, smallest sensible value); money is in pence.
_MONEY = {
    "receipt_from": (1000, 0),
    "second_approval_over": (10000, 0),
    "largest_claim": (50000, 1),
    "mileage_rate": (45, 1),
}
_WINDOW = "claim_window_days"
_WINDOW_DEFAULT = 60


class Settings:
    def __init__(self, db):
        self._db = db

    def pence(self, name):
        stored = self._db.get_meta(f"setting:{name}")
        return int(stored) if stored is not None else _MONEY[name][0]

    def window_days(self):
        stored = self._db.get_meta(f"setting:{_WINDOW}")
        return int(stored) if stored is not None else _WINDOW_DEFAULT

    def shown(self):
        with self._db.locked():
            values = {name: money.show(self.pence(name)) for name in _MONEY}
            values[_WINDOW] = self.window_days()
            return values

    def change(self, data):
        """Apply every setting named in `data`, or none if any is bad."""
        changes = {}
        for name, (_, smallest) in _MONEY.items():
            if name in data:
                pence = money.parse(data[name])
                if pence is None or pence < smallest:
                    raise Refusal('Please give a sensible sum, such as "10.00".', name)
                changes[name] = pence
        if _WINDOW in data:
            days = data[_WINDOW]
            if type(days) is not int or not 1 <= days <= 3650:
                raise Refusal("Please give a whole number of days, at least 1.", _WINDOW)
            changes[_WINDOW] = days
        with self._db.transaction():
            for name, value in changes.items():
                self._db.set_meta(f"setting:{name}", value)
        return self.shown()
