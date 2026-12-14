"""The limits the committee votes on. Money is held in pence."""

from . import mail, members, money
from .errors import bad_request

DEFAULTS = {
    "receipt_from": 1000,
    "second_approval_over": 10000,
    "largest_claim": 50000,
    "claim_window_days": 60,
    "mileage_rate": 45,
}
# Money settings for which nought makes sense ("every claim").
_MAY_BE_ZERO = {"receipt_from", "second_approval_over"}


def get(ctx):
    values = dict(DEFAULTS)
    for row in ctx.db.execute("SELECT name, value FROM settings"):
        values[row["name"]] = row["value"]
    return values


def _show(name, value):
    return value if name == "claim_window_days" else money.show(value)


def public(ctx):
    return {name: _show(name, value) for name, value in get(ctx).items()}


def _parse(name, value):
    if name != "claim_window_days":
        return money.parse(value, name, allow_zero=name in _MAY_BE_ZERO)
    if type(value) is not int or not 1 <= value <= 3660:
        raise bad_request("claim_window_days must be a whole number of days from 1 to 3660.")
    return value


def change(ctx, actor, data):
    """Apply the settings given; all are checked before any is saved."""
    old = get(ctx)
    new = {name: _parse(name, data[name]) for name in DEFAULTS if data.get(name) is not None}
    changed = {name: value for name, value in new.items() if value != old[name]}
    if not changed:
        return
    for name, value in changed.items():
        ctx.db.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (name, value))
    lines = [f"{n}: {_show(n, old[n])} -> {_show(n, v)}" for n, v in changed.items()]
    body = f"{members.display_name(actor)} changed the claim settings:\n\n" + "\n".join(lines)
    for treasurer in members.treasurers(ctx):
        mail.queue(ctx, treasurer, "settings", "The claim settings were changed", body)
