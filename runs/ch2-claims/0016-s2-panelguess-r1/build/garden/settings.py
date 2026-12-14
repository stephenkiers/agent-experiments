"""The limits that treasurers can change."""

from . import fields, mail
from .errors import Refused

# name: (starting value, kind). Money is in pence.
SETTINGS = {
    "receipt_from": (1000, "money"),
    "second_approval_over": (10000, "money"),
    "largest_claim": (50000, "money above zero"),
    "claim_window_days": (60, "days"),
    "mileage_rate": (45, "money above zero"),
}


def load(db):
    values = {name: start for name, (start, _) in SETTINGS.items()}
    values.update(dict(db.execute("SELECT name, value FROM settings").fetchall()))
    return values


def _show(name, value):
    return value if SETTINGS[name][1] == "days" else fields.pounds(value)


def public(db):
    return {name: _show(name, value) for name, value in load(db).items()}


def change(db, actor, body):
    """Apply whichever settings are in the body, all or none of them."""
    current = load(db)
    changes = []
    for name, (_, kind) in SETTINGS.items():
        if name not in body:
            continue
        if kind == "days":
            value = fields.whole_number(body[name], name, 0, 3650)
        else:
            value = fields.money(body[name], name, allow_zero=kind == "money")
        if value != current[name]:
            db.execute("INSERT OR REPLACE INTO settings (name, value) VALUES (?, ?)",
                       (name, value))
            changes.append(f"{name}: {_show(name, current[name])} -> {_show(name, value)}")
    if not changes and not any(name in body for name in SETTINGS):
        raise Refused(400, "send at least one of: " + ", ".join(SETTINGS))
    if changes:
        for treasurer in db.execute("SELECT * FROM members WHERE treasurer AND NOT removed"):
            mail.settings_change(db, treasurer, actor["name"], changes)
