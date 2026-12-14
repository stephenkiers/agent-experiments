"""The limits the committee votes on. Money is stored in pence."""
from .errors import invalid
from .money import format_money, parse_money

DAYS = "claim_window_days"
# name -> (default, smallest sensible value)
SETTINGS = {
    "receipt_from": (1000, 0),
    "second_approval_over": (10000, 0),
    DAYS: (60, 1),
    "largest_claim": (50000, 1),
    "mileage_rate": (45, 1),
}


def defaults():
    return {name: default for name, (default, _) in SETTINGS.items()}


def view(state):
    return {name: value if name == DAYS else format_money(value)
            for name, value in state["settings"].items()}


def update(state, body):
    """Apply every setting given, or none of them if any is wrong."""
    changes = {}
    for name, (_, smallest) in SETTINGS.items():
        if name not in body:
            continue
        value = body[name]
        if name == DAYS:
            if type(value) is not int or not smallest <= value <= 3650:
                raise invalid(name, "Give a whole number of days, from 1 to 3650.")
        else:
            value = parse_money(value, name)
            if value < smallest:
                raise invalid(name, "That amount is too small for this setting.")
        changes[name] = value
    state["settings"].update(changes)
