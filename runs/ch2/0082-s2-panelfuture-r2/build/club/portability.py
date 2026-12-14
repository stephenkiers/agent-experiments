"""Taking everything out as one JSON file, and loading it into an empty server.

Settings and email wording are copied by hand. Logins are not carried over.
"""
import json
import re

FORMAT = "walking-club-export"
VERSION = 1
# In an order that satisfies the references between them.
TABLES = ("members", "trips", "trip_contacts", "bookings", "reminders", "log", "mail", "meta")


def export(app, conn):
    data = {"format": FORMAT, "version": VERSION, "exported_at": app.clock.now()}
    for table in TABLES:
        data[table] = [dict(row) for row in conn.execute(f"SELECT * FROM {table} ORDER BY rowid")]
    for row in data["mail"]:
        if row["kind"] == "login":  # a working login link must not travel in a file
            row["body"] = re.sub(r"token=[\w-]+", "token=removed", row["body"])
            row["gave_up"] = 1
            row["attempts"] = max(row["attempts"], 1)
            row["last_error"] = row["last_error"] or "Not sent before the club's data moved"
    return data


def is_empty(conn):
    return not any(conn.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone()
                   for table in ("members", "trips"))


def load(conn, path):
    """Load an export. Raises if the file is not one, and then changes nothing."""
    with open(path, encoding="utf-8-sig") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or data.get("format") != FORMAT or data.get("version") != VERSION:
        raise ValueError("not a walking club export this version can read")
    for table in TABLES:
        columns = [row["name"] for row in conn.execute(f"PRAGMA table_info({table})")]
        marks = ", ".join("?" * len(columns))
        conn.executemany(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({marks})",
                         [[row[column] for column in columns] for row in data[table]])
