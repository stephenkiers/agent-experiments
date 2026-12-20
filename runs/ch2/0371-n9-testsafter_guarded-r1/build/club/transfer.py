"""The club's records as one JSON file: GET /export, and IMPORT_FILE at start-up.

Logins and queued emails are left out. A column missing from a file takes its
default, so files from before a column was added still load.
"""
import json
import sqlite3

from .common import log

TABLES = ("members", "trips", "contacts", "bookings", "reminded", "history")


class ImportFailed(Exception):
    pass


def export(work):
    return {table: [dict(row) for row in work.conn.execute(f"SELECT * FROM {table}")]
            for table in TABLES}


def load(work, path):
    """Fill an empty club from an export. Does nothing if there are records already,
    so a restart with IMPORT_FILE still set is harmless. The caller's transaction
    makes it all or nothing."""
    if any(work.conn.execute(f"SELECT 1 FROM {table}").fetchone()
           for table in ("members", "trips")):
        log.warning("IMPORT_FILE ignored: there are already records in DATA_DIR")
        return
    try:
        with open(path, encoding="utf-8-sig") as file:
            data = json.load(file)
        if not isinstance(data, dict) or not all(isinstance(data.get(t), list) for t in TABLES):
            raise ImportFailed("it is not an export of this service")
        for table in TABLES:
            _insert(work.conn, table, data[table])
    except (OSError, ValueError, OverflowError, RecursionError, sqlite3.Error) as error:
        raise ImportFailed(str(error))
    # An imported club has its organisers already: don't bring back a removed one.
    if work.conn.execute("SELECT 1 FROM members WHERE organiser AND active").fetchone():
        work.conn.execute("INSERT OR IGNORE INTO meta VALUES ('seeded', '1')")


def _insert(conn, table, rows):
    known = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]
    for row in rows:
        if not isinstance(row, dict) or not row or not set(row) <= set(known):
            raise ImportFailed(f"an entry under {table!r} isn't in the expected form")
        # Column names are checked against the table above.
        conn.execute(f"INSERT INTO {table} ({', '.join(row)}) "
                     f"VALUES ({', '.join('?' * len(row))})", list(row.values()))
