"""The limits treasurers can change, and the category list."""
from . import mail, rules
from .errors import Refused

# name -> (default as stored, is it money?, smallest allowed)
SETTINGS = {
    "receipt_from": (1000, True, 0),
    "second_approval_over": (10000, True, 0),
    "claim_window_days": (60, False, 0),
    "largest_claim": (50000, True, 1),
    "mileage_rate": (45, True, 1),
}
MAX_WINDOW_DAYS = 36500


def load_categories(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return [line.strip() for line in f if line.strip()]
    except FileNotFoundError:
        print(f"warning: {path} not found; the only category is 'other'")
        return []


def category(categories, value):
    """The category as the list spells it. None or blank means 'other'."""
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise Refused(400, "category must be text")
    wanted = value.strip().casefold() or "other"
    for name in categories:
        if name.casefold() == wanted:
            return name
    if wanted == "other":
        return "other"
    raise Refused(400, "category is not on the list", categories=categories)


def current(db):
    values = {name: spec[0] for name, spec in SETTINGS.items()}
    values.update((row["name"], row["value"]) for row in db.execute("SELECT * FROM settings"))
    return values


def _shown(name, value):
    return rules.pounds(value) if SETTINGS[name][1] else value


def view(db):
    return {name: _shown(name, value) for name, value in current(db).items()}


def update(db, actor, body):
    """Change any of the settings. All are checked before any is saved."""
    old = current(db)
    changes = {}
    for name, (_, is_money, smallest) in SETTINGS.items():
        if name not in body:
            continue
        if is_money:
            value = rules.pence(body[name], name)
        else:
            value = body[name]
            if type(value) is not int or value > MAX_WINDOW_DAYS:
                raise Refused(400, f"{name} must be a whole number of days")
        if value < smallest:
            raise Refused(400, f"{name} is too small")
        if value != old[name]:
            changes[name] = value
    if not changes:
        return
    for name, value in changes.items():
        db.execute("INSERT OR REPLACE INTO settings (name, value) VALUES (?, ?)", (name, value))
    lines = [f"{name}: {_shown(name, old[name])} -> {_shown(name, value)}"
             for name, value in changes.items()]
    others = db.execute(
        "SELECT email FROM members WHERE treasurer AND active AND id != ?", (actor["id"],))
    for row in others.fetchall():
        mail.queue(db, row["email"], "Garden claims: settings changed",
                   f"{actor['name']} changed these settings:\n\n" + "\n".join(lines), "settings")
