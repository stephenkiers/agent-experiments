"""The limits the committee votes on. Money settings are stored in pence."""

from . import money
from .errors import Refusal

# name: (starting value, smallest allowed)
MONEY = {
    "receipt_from": (1000, 0),
    "second_approval_over": (10000, 0),
    "largest_claim": (50000, 1),
    "mileage_rate": (45, 1),
}
DAYS = "claim_window_days"
DEFAULTS = {**{name: start for name, (start, _) in MONEY.items()}, DAYS: 60}


def load(db):
    """All settings, money in pence."""
    stored = {row["name"]: row["value"] for row in db.all("SELECT * FROM settings")}
    return {**DEFAULTS, **stored}


def _shown(values):
    return {name: value if name == DAYS else money.show(value) for name, value in values.items()}


def read(app, request):
    return 200, _shown(load(app.db))


def write(app, request):
    changes = {}
    for name, (_, smallest) in MONEY.items():
        if name in request.data:
            pence = money.parse(request.data[name])
            if pence is None or pence < smallest:
                raise Refusal(f'{name} must be an amount of money, written like "10.00".', name)
            changes[name] = pence
    if DAYS in request.data:
        days = request.data[DAYS]
        if type(days) is not int or not 1 <= days <= 3650:
            raise Refusal(f"{DAYS} must be a whole number of days, from 1 to 3650.", DAYS)
        changes[DAYS] = days
    for name, value in changes.items():
        app.db.run("INSERT OR REPLACE INTO settings VALUES (?, ?)", name, value)
    return read(app, request)
