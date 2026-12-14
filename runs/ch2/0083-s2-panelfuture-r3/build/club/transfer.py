"""Moving the club: everything in one JSON file, and reading it back.

Logins are deliberately left out, so people ask for a new link after a move.
"""
import json
import logging
import os

from . import clock, templates
from .errors import StartupError

FORMAT = "walking-club-export"
VERSION = 1

# Export name -> database table. Columns are exported as they are stored.
TABLES = {
    "members": "members",
    "trips": "trips",
    "trip_contacts": "trip_contacts",
    "bookings": "bookings",          # waiting order is the order of "id"
    "reminders_sent": "reminders",
    "log": "log",
    "unsent_mail": "mail",           # includes everything on the failed list
}


def export(app):
    data = {"format": FORMAT, "version": VERSION,
            "exported_at": clock.iso(app.clock.now()), "settings": app.config.values,
            "email_wording": {kind: text for kind in templates.STANDARD
                              if (text := app.templates.source(kind)) is not None}}
    for name, table in TABLES.items():
        data[name] = [dict(row) for row in app.db.all(f"SELECT * FROM {table} ORDER BY rowid")]
    # A login link is a login, so it does not travel.
    data["unsent_mail"] = [row for row in data["unsent_mail"] if row["kind"] != "login"]
    return data


def read(path):
    try:
        with open(path, encoding="utf-8-sig") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as problem:
        raise StartupError(f"cannot read IMPORT_FILE {path}: {problem}") from None
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise StartupError(f"IMPORT_FILE {path} is not an export from this service")
    if data.get("version") != VERSION:
        raise StartupError(f"IMPORT_FILE is export version {data.get('version')}; this server "
                           f"reads version {VERSION}")
    return data


def load(app, data):
    """Fill an empty database. Runs inside one transaction: all or nothing."""
    try:
        for name, table in TABLES.items():
            columns = {row["name"] for row in app.db.all(f"PRAGMA table_info({table})")}
            for row in data[name]:
                if not set(row) <= columns:
                    raise ValueError(f"unexpected fields in {name}")
                app.db.insert(table, **row)
    except Exception as problem:
        raise StartupError(f"IMPORT_FILE is damaged, nothing was imported: {problem!r}") from None


def restore_wording(app, wording):
    """Keep reworded emails that differ from this copy's templates/ folder."""
    for kind, text in wording.items():
        if kind in templates.STANDARD and text != app.templates.source(kind):
            os.makedirs(app.templates.override_dir, exist_ok=True)
            path = os.path.join(app.templates.override_dir, f"{kind}.txt")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
            logging.warning("Imported reworded email saved as %s", path)
