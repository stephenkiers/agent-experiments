"""The claim rules treasurers can change, and the category list."""

from . import mail, members
from .errors import bad_input
from .money import format_pounds, parse_pounds

# Starting values. Money is in pence.
DEFAULTS = {
    "receipt_from": 1000,
    "second_approval_over": 10000,
    "largest_claim": 50000,
    "mileage_rate": 45,
    "claim_window_days": 60,
}
MUST_BE_ABOVE_ZERO = {"largest_claim", "mileage_rate"}
LONGEST_WINDOW = 36500  # days


def load_categories(path):
    """One category per line. `other` is always accepted."""
    try:
        with open(path, encoding="utf-8-sig") as file:
            lines = [line.strip() for line in file]
    except FileNotFoundError:
        lines = []
    categories = list(dict.fromkeys(line for line in lines if line))
    if "other" not in (c.casefold() for c in categories):
        categories.append("other")
    return categories


def ensure_defaults(conn):
    for key, value in DEFAULTS.items():
        conn.execute("INSERT OR IGNORE INTO settings VALUES (?, ?)", (key, value))


def read(conn):
    return dict(conn.execute("SELECT key, value FROM settings").fetchall())


def _format(key, value):
    return value if key == "claim_window_days" else format_pounds(value)


def _parse(key, value):
    if key == "claim_window_days":
        if type(value) is not int or not 1 <= value <= LONGEST_WINDOW:
            raise bad_input(f"{key} must be a whole number of days, 1 or more.", key)
        return value
    pence = parse_pounds(value)
    if pence is None or value[-3:-2] != ".":
        raise bad_input(f'{key} must be in pounds with two decimals, like "12.50".', key)
    if pence == 0 and key in MUST_BE_ABOVE_ZERO:
        raise bad_input(f"{key} must be more than zero.", key)
    return pence


def as_json(conn, categories):
    current = read(conn)
    return {**{key: _format(key, current[key]) for key in DEFAULTS}, "categories": categories}


def update(conn, actor, body, categories):
    # Check everything before changing anything.
    wanted = {key: _parse(key, body[key]) for key in DEFAULTS if key in body}
    current = read(conn)
    changes = []
    for key, value in wanted.items():
        if value != current[key]:
            conn.execute("UPDATE settings SET value = ? WHERE key = ?", (value, key))
            changes.append(f"{key}: {_format(key, current[key])} -> {_format(key, value)}")
    if changes:
        for treasurer in members.treasurers(conn):
            mail.queue(
                conn,
                treasurer["email"],
                "settings_changed",
                "A claim setting was changed",
                f"{actor['name']} changed:\n\n" + "\n".join(changes) + "\n",
            )
    return 200, as_json(conn, categories)
