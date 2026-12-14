"""The limits a treasurer can change without a developer (S2).

They are read and changed over `/settings`, kept in the data folder, and used at once.
"""

from __future__ import annotations

from . import money
from .refusals import bad
from .reversals import reversed_is
from .storage import Store

NO_LIMIT = "1000000.00"


def defaults() -> dict:
    return {
        "receipt_from": NO_LIMIT if reversed_is("F1") else "10.00",           # F1
        "second_approval_over": NO_LIMIT if reversed_is("F3") else "100.00",  # F3
        "claim_window_days": 100000 if reversed_is("F6") else 60,             # F6
        "largest_claim": NO_LIMIT if reversed_is("E6") else "500.00",         # E6
        "mileage_rate": "0.45",                                               # C12
    }


class Settings:
    def __init__(self, store: Store):
        self._store = store
        self._changed = store.read("settings", {})

    def shown(self) -> dict:
        return {**defaults(), **self._changed}

    def pence(self, name: str) -> int:
        return money.pence(self.shown()[name], name)

    def number(self, name: str) -> int:
        return int(self.shown()[name])

    def change(self, wanted: dict) -> dict:
        known = defaults()
        fresh = {}
        for name, value in wanted.items():
            if name not in known:
                raise bad(name, f"There is no setting called {name}.", "unknown_setting")
            if isinstance(known[name], int):
                if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                    raise bad(name, "That setting must be a whole number of days, one or more.")
                fresh[name] = value
            else:
                fresh[name] = money.pounds(money.pence(value, name))
        self._changed = {**self._changed, **fresh}
        self._store.write("settings", self._changed)
        return self.shown()
