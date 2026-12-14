"""The limits the committee votes on, and the list of claim categories."""

from . import fields, members
from .clock import stamp
from .errors import Refused

MONEY_DEFAULTS = {  # in pence
    "receipt_from": 1000,
    "second_approval_over": 10000,
    "largest_claim": 50000,
    # Held for the screens to work out travel claims; the service does not use it.
    "mileage_rate": 45,
}
WINDOW = "claim_window_days"
DEFAULTS = {**MONEY_DEFAULTS, WINDOW: 60}


def load_categories(path):
    names = []
    if path.exists():
        names = [line.strip() for line in path.read_text(encoding="utf-8-sig").splitlines()]
    names = list(dict.fromkeys(name for name in names if name))
    if "other" not in (name.casefold() for name in names):
        names.append("other")
    return names


def current(db):
    """All settings as integers (money in pence)."""
    saved = dict(db.execute("SELECT key, value FROM settings").fetchall())
    return {key: saved.get(key, default) for key, default in DEFAULTS.items()}


def show(key, value):
    return value if key == WINDOW else fields.pounds(value)


def get(app, request):
    return 200, {key: show(key, value) for key, value in current(app.db).items()}


def categories(app, request):
    return 200, {"categories": app.categories}


def history(app, request):
    request.require_reader()
    rows = app.db.execute("SELECT * FROM settings_history ORDER BY rowid").fetchall()
    return 200, {"changes": [
        {"when": row["at"], "who": row["who"], "setting": row["key"],
         "old": row["old"], "new": row["new"]} for row in rows]}


def put(app, request):
    request.require_treasurer()
    before = current(app.db)
    changes = {}
    for key in DEFAULTS:
        if key not in request.body:
            continue
        value = request.body[key]
        if key == WINDOW:
            if type(value) is not int or not 0 <= value <= 3650:
                raise Refused(400, f"{key} must be a whole number of days, 0 to 3650")
        else:
            value = fields.pence(value, key)
            if key == "largest_claim" and value == 0:
                raise Refused(400, "largest_claim must be more than zero")
        if value != before[key]:
            changes[key] = value

    now = stamp(app.clock.now())
    for key, value in changes.items():
        app.db.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (key, value))
        app.db.execute("INSERT INTO settings_history VALUES (?, ?, ?, ?, ?)",
                       (now, request.member["id"], key,
                        str(show(key, before[key])), str(show(key, value))))
    if changes:
        lines = [f"{key}: {show(key, before[key])} -> {show(key, value)}"
                 for key, value in changes.items()]
        members.tell_other_treasurers(
            app, request.member, "Claim settings changed",
            f"{request.member['name']} changed the claim settings:\n\n" + "\n".join(lines))
    return get(app, request)
