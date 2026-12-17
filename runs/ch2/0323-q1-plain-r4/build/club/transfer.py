"""Taking everything out as one JSON document, and loading it again.

Logins are not included: after a move, members ask for a new link.
"""

import json
import sqlite3

from .clock import iso, parse_time
from .errors import SetupError

FORMAT = "walking-club-export"

# table: {column: allowed types}. This is also the order they are loaded in.
_INT, _TEXT, _NONE = (int,), (str,), (type(None),)
TABLES = {
    "members": {"id": _INT, "email": _TEXT, "email_key": _TEXT, "name": _TEXT, "phone": _TEXT,
                "organiser": _INT, "active": _INT},
    "trips": {"id": _INT, "title": _TEXT, "starts_at": _INT, "places": _INT, "cancelled": _INT,
              "alerted_for": _INT + _NONE, "meeting_point": _TEXT,
              "reserve_limit": _INT + _NONE},
    "contacts": {"trip_id": _INT, "member_id": _INT},
    "bookings": {"id": _INT, "trip_id": _INT, "member_id": _INT, "guests": _TEXT, "going": _INT,
                 "offer": _TEXT + _NONE, "offer_expires": _INT + _NONE, "lapsed": _INT},
    "reminders": {"trip_id": _INT, "member_id": _INT, "starts_at": _INT},
    "log": {"id": _INT, "at": _INT, "by": _TEXT, "action": _TEXT, "member": _TEXT + _NONE,
            "trip_id": _INT + _NONE},
    "mail": {"id": _INT, "at": _INT, "kind": _TEXT, "recipient": _TEXT, "subject": _TEXT,
             "body": _TEXT, "reply_to": _TEXT, "error": _TEXT + _NONE},
}
# Stored as seconds or JSON text; written out as readable times and real lists.
# Columns an older export may lack, and the value they then get.
_DEFAULTS = {("trips", "meeting_point"): "", ("trips", "reserve_limit"): None}
_TIMES = {"starts_at", "alerted_for", "offer_expires", "at"}
_LISTS = {"guests", "reply_to"}


def export(app):
    document = {"format": FORMAT, "version": 1}
    for table, columns in TABLES.items():
        # Unsent login links are secrets and are not carried across.
        where = " WHERE NOT (kind = 'login' AND error IS NULL)" if table == "mail" else ""
        rows = []
        for row in app.store.all(f"SELECT * FROM {table}{where} ORDER BY rowid"):
            item = {column: row[column] for column in columns}
            for column, value in item.items():
                if column in _TIMES and value is not None:
                    item[column] = iso(value, app.config.zone)
                elif column in _LISTS:
                    item[column] = json.loads(value)
            rows.append(item)
        document[table] = rows
    return document


def _value(column, value, types):
    if column in _TIMES and value is not None:
        value = parse_time(value)
    elif column in _LISTS:
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise ValueError(f"{column} must be a list of text")
        value = json.dumps(value)
    if type(value) not in types:
        raise ValueError(f"{column} has the wrong kind of value")
    return value


def load(app, path):
    """Load an export into an empty store. Call inside a transaction."""
    try:
        with open(path, encoding="utf-8-sig") as handle:
            document = json.load(handle)
        if document.get("format") != FORMAT or document.get("version") != 1:
            raise ValueError("it is not an export from this service")
        for table, columns in TABLES.items():
            names = ", ".join(columns)
            marks = ", ".join("?" * len(columns))
            for item in document[table]:
                values = [
                    _value(c, item[c] if (table, c) not in _DEFAULTS or c in item
                           else _DEFAULTS[(table, c)], types)
                    for c, types in columns.items()
                ]
                app.store.run(f"INSERT INTO {table} ({names}) VALUES ({marks})", *values)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError,
            sqlite3.Error) as error:
        raise SetupError(f"The import file cannot be loaded ({type(error).__name__}: {error}).")
