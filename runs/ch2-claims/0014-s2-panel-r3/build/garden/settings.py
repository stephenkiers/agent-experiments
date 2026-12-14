"""Rules the committee votes on, which treasurers change with PUT /settings."""
from . import members, messages
from .common import Refused, format_money, parse_money

# Stored as whole numbers: pence for money, days for the claim window.
DEFAULTS = {
    "receipt_from": 1000,
    "second_approval_over": 10000,
    "largest_claim": 50000,
    "claim_window_days": 60,
    "mileage_rate": 45,
}


def load(conn):
    stored = {row["name"]: row["value"] for row in conn.execute("SELECT * FROM settings")}
    return {**DEFAULTS, **stored}


def as_json(values):
    return {name: value if name == "claim_window_days" else format_money(value)
            for name, value in values.items()}


def _parse(name, value):
    if name == "claim_window_days":
        if type(value) is not int or not 1 <= value <= 3650:
            raise Refused(400, "'claim_window_days' must be a whole number from 1 to 3650")
        return value
    pence = parse_money(value, name)
    if pence == 0 and name in ("largest_claim", "mileage_rate"):
        raise Refused(400, f"'{name}' must be more than nothing")
    return pence


def get(request):
    return 200, as_json(load(request.conn))


def put(request):
    """Changes any of the settings; those left out stay as they are."""
    request.require_treasurer()
    current = load(request.conn)
    # Check everything before changing anything.
    new = {name: _parse(name, request.body[name]) for name in DEFAULTS if name in request.body}
    changed = {name: value for name, value in new.items() if value != current[name]}
    for name, value in changed.items():
        request.conn.execute("INSERT OR REPLACE INTO settings (name, value) VALUES (?, ?)",
                             (name, value))
    if changed:
        before, after = as_json(current), as_json(load(request.conn))
        lines = "\n".join(f"{name}: {before[name]} -> {after[name]}" for name in changed)
        for treasurer in members.treasurers(request.conn):
            if treasurer["id"] != request.user["id"]:
                messages.notice(request.conn, treasurer, "Claim settings changed",
                                f"{request.user['name']} changed:\n\n{lines}")
    return 200, as_json(load(request.conn))
