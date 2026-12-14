"""Taking everything out as one JSON document, and starting from one.

Login links and sessions are left out: they are credentials, not club records.
"""
import json

from .clock import parse
from .errors import StartupError

FORMAT = "walking-club-export"
VERSION = 1
NONE = type(None)

# Every table and column that is carried over, with the types a value may have.
# Order matters: rows are loaded after the rows they refer to.
TABLES = {
    "members": {"id": int, "email": str, "name": str, "phone": str, "organiser": int,
                "active": int},
    "trips": {"id": int, "title": str, "starts_at": str, "places": int, "cancelled": int,
              "alerted_for": (str, NONE)},
    "contacts": {"trip_id": int, "member_id": int},
    "bookings": {"id": int, "trip_id": int, "member_id": int, "status": str, "guests": str,
                 "offered": (str, NONE), "offer_until": (str, NONE),
                 "reminded_for": (str, NONE)},
    "log": {"id": int, "at": str, "by": str, "action": str, "member": (str, NONE),
            "trip_id": (int, NONE)},
    "mail": {"id": str, "message": str, "failed_at": (str, NONE), "error": (str, NONE)},
}


def export(conn):
    document = {"format": FORMAT, "version": VERSION}
    for table, columns in TABLES.items():
        rows = conn.execute(f"SELECT {', '.join(columns)} FROM {table} ORDER BY rowid")
        document[table] = [dict(r) for r in rows]
    return document


def _check_values(row):
    """Fail now, not later, on a value the service could not read back."""
    for column in ("starts_at", "offer_until", "at", "failed_at"):
        if row.get(column) is not None:
            parse(row[column])
    if "guests" in row and not all(isinstance(g, str) for g in json.loads(row["guests"])):
        raise ValueError("a guest name is not text")
    if "message" in row:
        dict(json.loads(row["message"]))


def import_file(db, path):
    """Load an export into an empty database, all of it or nothing."""
    try:
        with open(path, encoding="utf-8") as f:
            document = json.load(f)
        if document["format"] != FORMAT or document["version"] != VERSION:
            raise ValueError("it is not an export from this service")
        with db.transaction() as conn:
            for table, columns in TABLES.items():
                for row in document[table]:
                    if set(row) != set(columns) or not all(
                            isinstance(row[c], t) for c, t in columns.items()):
                        raise ValueError(f"a row in {table} has the wrong fields")
                    _check_values(row)
                    conn.execute(
                        f"INSERT INTO {table} ({', '.join(columns)}) "
                        f"VALUES ({', '.join('?' * len(columns))})",
                        [row[c] for c in columns])
    except Exception as e:
        reason = " ".join(f"{type(e).__name__}: {e}".split())
        raise StartupError(f"Cannot import {path} ({reason}).")
