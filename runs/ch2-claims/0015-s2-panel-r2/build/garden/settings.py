"""The limits the committee votes on, and the category list."""
from . import mail, members
from .common import Refused, pence, pounds

# Money is held in pence. These are the values until a treasurer changes them.
DEFAULTS = {
    "receipt_from": 1000,            # claims of this or more must say where the receipt is
    "second_approval_over": 10000,   # claims over this need two treasurers
    "largest_claim": 50000,
    "claim_window_days": 60,
    "mileage_rate": 45,              # per mile
}


def load(db):
    stored = dict(db.execute("SELECT name, value FROM settings").fetchall())
    return {**DEFAULTS, **stored}


def _shown(name, value):
    return value if name == "claim_window_days" else pounds(value)


def public(db):
    return {name: _shown(name, value) for name, value in load(db).items()}


def _parse(name, value):
    if name == "claim_window_days":
        if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) < 6:
            value = int(value)
        if type(value) is not int or not 1 <= value <= 3650:
            raise Refused(400, "'claim_window_days' must be a whole number of days, 1 to 3650")
        return value
    amount = pence(value, name)
    if name == "largest_claim" and amount == 0:
        raise Refused(400, "'largest_claim' must be more than nothing")
    return amount


def change(db, actor, data):
    before = load(db)
    # Parse everything first, so that one bad value changes nothing.
    wanted = {name: _parse(name, data[name]) for name in DEFAULTS if name in data}
    changed = {name: value for name, value in wanted.items() if value != before[name]}
    if not changed:
        return
    for name, value in changed.items():
        db.execute("REPLACE INTO settings VALUES (?, ?)", (name, value))
    lines = "".join(f"{n}: {_shown(n, before[n])} -> {_shown(n, v)}\n" for n, v in changed.items())
    for other in members.treasurers(db):
        if other["id"] != actor["id"]:
            mail.queue(db, other["email"], "notice", "Garden claim settings changed",
                       f"{actor['name']} changed:\n\n{lines}")


def read_categories(path):
    """One category per line. 'other' always exists, as it is the default."""
    names = [line.strip() for line in path.read_text(encoding="utf-8-sig").splitlines()]
    names = [name for name in names if name]
    return names if "other" in names else names + ["other"]
