"""The organisers' log, and taking everything out or putting it back."""
import json

from . import clock
from .db import insert

FORMAT = 1
# Exported table -> how to order it. Logins are deliberately left out.
TABLES = {"members": "id", "trips": "id", "contacts": "trip_id, member_id",
          "bookings": "trip_id, seq", "reminders": "trip_id, member_id, time_version",
          "log": "id", "mail": "id"}
JSON_COLUMNS = {"guests", "details", "reply_to", "guard"}


def read_log(tx, trip_id=None, member_id=None):
    rows = tx.all(
        "SELECT l.*, a.name AS actor_name, m.name AS member_name, t.title AS trip_title "
        "FROM log l LEFT JOIN members a ON a.id = l.actor_id "
        "LEFT JOIN members m ON m.id = l.member_id LEFT JOIN trips t ON t.id = l.trip_id "
        "WHERE (?1 IS NULL OR l.trip_id = ?1) AND (?2 IS NULL OR l.member_id = ?2) "
        "ORDER BY l.id", trip_id, member_id)
    return [{**dict(r), "details": json.loads(r["details"]),
             "at_local": clock.local(r["at"], tx.config.zone)} for r in rows]


def export(tx):
    result = {"format": FORMAT, "exported_at": tx.now_text, "config": tx.config.values}
    for table, order in TABLES.items():
        # Of the mail, only what has not been delivered is worth keeping.
        where = "WHERE status IN ('pending', 'failed')" if table == "mail" else ""
        rows = [dict(r) for r in tx.all(f"SELECT * FROM {table} {where} ORDER BY {order}")]
        for row in rows:
            for column in JSON_COLUMNS & row.keys():
                row[column] = json.loads(row[column])
            if table == "mail" and row["kind"] == "login":
                row.update(body="", status="failed")
        result[table] = rows
    return result


def read_export(path):
    try:
        with open(path, encoding="utf-8-sig") as source:
            data = json.load(source)
        if data.get("format") != FORMAT:
            raise ValueError("not an export from this service")
        return data
    except (OSError, ValueError, AttributeError) as error:
        raise SystemExit(f"cannot import {path}: {error}")


def restore(tx, data):
    for table in TABLES:
        for row in data[table]:
            insert(tx.conn, table, **{k: json.dumps(v) if k in JSON_COLUMNS else v
                                      for k, v in row.items()})
