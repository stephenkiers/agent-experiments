"""GET /export, and loading such a file into an empty club (IMPORT_FILE).

Logins and unsent mail are left out. A column that a file does not have takes its default, so
files made by earlier versions still load.
"""
import json
import sqlite3

TABLES = ("members", "trips", "contacts", "bookings", "reminded", "log")


def export(db):
    return {table: [dict(row) for row in db.all(f"SELECT * FROM {table}")] for table in TABLES}


def load(db, path):
    """Do nothing if the club already has members; otherwise load everything or nothing."""
    with db.transaction():
        if db.one("SELECT 1 FROM members") is not None:
            return False
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            for table in TABLES:
                known = {c["name"] for c in db.all(f"PRAGMA table_info({table})")}
                for row in data.get(table, []):
                    # Column names go into the SQL, so only real ones are allowed.
                    if not row or not set(row) <= known:
                        raise ValueError(f"unexpected fields in {table}")
                    db.run(f"INSERT INTO {table} ({','.join(row)}) "
                           f"VALUES ({','.join('?' * len(row))})", *row.values())
        except (OSError, ValueError, TypeError, AttributeError, OverflowError,
                sqlite3.Error) as error:
            raise ValueError(f"IMPORT_FILE could not be loaded: {error}")
    return True
