"""Taking everything out as one JSON document, and starting a server from it.

Login links and sessions are left out: members simply log in again.
"""

import json
import sqlite3

from .errors import StartupError
from .mail import redact

FORMAT = 1
# Tables in an order that satisfies their references, with their columns and types.
_NUMBER = (int, float)
_MAYBE_TEXT = (str, type(None))
TABLES = {
    "members": {"id": int, "email": str, "email_key": str, "name": str, "phone": str,
                "organiser": int, "active": int},
    "trips": {"id": int, "title": str, "starts_at": _NUMBER, "places": int,
              "cancelled": int, "alerted": int},
    "contacts": {"trip_id": int, "member_id": int},
    "bookings": {"id": int, "trip_id": int, "member_id": int, "guests": str, "status": str,
                 "offer": _MAYBE_TEXT, "offer_expires": (int, float, type(None)),
                 "told": int, "lapsed": int},
    "reminders": {"trip_id": int, "member_id": int},
    "log": {"id": int, "at": _NUMBER, "by_email": str, "action": str,
            "member_email": _MAYBE_TEXT, "trip_id": (int, type(None))},
    "mail": {"id": int, "at": _NUMBER, "message": str, "status": str, "error": _MAYBE_TEXT},
}


def export(service):
    document = {"format": FORMAT}
    for table, columns in TABLES.items():
        rows = [dict(row) for row in service.db.all(
            f"SELECT {', '.join(columns)} FROM {table} ORDER BY rowid")]
        if table == "mail":
            rows = [{**r, "message": json.dumps(redact(json.loads(r["message"])))}
                    for r in rows
                    # An unsent login link is useless without its stored token.
                    if r["status"] == "failed" or json.loads(r["message"])["kind"] != "login"]
        document[table] = rows
    return document


def import_file(db, path):
    """Load an export into an empty database: all of it, or none of it."""
    try:
        with open(path, encoding="utf-8") as handle:
            document = json.load(handle)
        if document["format"] != FORMAT:
            raise ValueError("unknown format")
        with db.transaction():
            for table, columns in TABLES.items():
                for row in document[table]:
                    _insert(db, table, columns, row)
    except (OSError, ValueError, KeyError, TypeError, OverflowError, sqlite3.Error) as error:
        raise StartupError(f"Cannot import {path}: {type(error).__name__}: {error}") from error


def _insert(db, table, columns, row):
    for column, kind in columns.items():
        if not isinstance(row[column], kind):
            raise ValueError(f"bad value for {table}.{column}")
    if table == "bookings":
        guests = json.loads(row["guests"])
        if not isinstance(guests, list) or not all(isinstance(g, str) for g in guests):
            raise ValueError("bad guest list")
    if table == "mail":
        message = json.loads(row["message"])
        if not {"to", "subject", "body", "kind", "reply_to"} <= set(message):
            raise ValueError("bad mail message")
    marks = ", ".join("?" * len(columns))
    db.run(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({marks})",
           *(row[column] for column in columns))
