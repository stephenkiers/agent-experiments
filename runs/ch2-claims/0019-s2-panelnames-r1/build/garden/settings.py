"""The five limits treasurers can change. Money is held in pence."""
import json

from . import fields, members
from .errors import invalid

DEFAULTS = {
    "receipt_from": 1000,
    "second_approval_over": 10000,
    "largest_claim": 50000,
    "claim_window_days": 60,
    "mileage_rate": 45,
}


def current(work):
    stored = dict(work.db.execute("SELECT name, value FROM settings").fetchall())
    return {**DEFAULTS, **stored}


def _show(name, value):
    return value if name == "claim_window_days" else fields.pounds(value)


def _read(name, value):
    if name == "claim_window_days":
        if type(value) is not int or not 0 <= value <= 36500:
            raise invalid("Enter a whole number of days, 0 or more.", name)
        return value
    return fields.money(value, name, allow_zero=name in ("receipt_from", "second_approval_over"))


def view(work, include_history):
    result = {name: _show(name, value) for name, value in current(work).items()}
    if include_history:
        result["history"] = [
            {"at": row["at"], "member_id": row["member_id"],
             "name": members.find(work, row["member_id"])["name"],
             "changes": json.loads(row["changes"])}
            for row in work.db.execute("SELECT * FROM settings_history ORDER BY n")]
    return result


def change(work, actor, data):
    old = current(work)
    wanted = {name: _read(name, data[name]) for name in DEFAULTS if name in data}
    changes = {name: {"old": _show(name, old[name]), "new": _show(name, value)}
               for name, value in wanted.items() if value != old[name]}
    if not changes:
        return
    for name in changes:
        work.db.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (name, wanted[name]))
    work.db.execute("INSERT INTO settings_history (at, member_id, changes) VALUES (?, ?, ?)",
                    (work.stamp, actor["id"], json.dumps(changes)))
    lines = "".join(f"{name}: {c['old']} -> {c['new']}\n" for name, c in changes.items())
    for treasurer in members.treasurers(work):
        if treasurer["id"] != actor["id"]:
            work.send(treasurer["email"], "Garden claims settings changed",
                      f"{actor['name']} changed these settings:\n\n{lines}", "settings")
