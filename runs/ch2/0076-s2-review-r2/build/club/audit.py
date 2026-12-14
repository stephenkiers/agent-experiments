"""The record of what organisers did, and when."""
import json

from . import clock


def record(tx, actor, action, member_id=None, trip_id=None, **details):
    """`actor` is the organiser's row, or None for the server itself."""
    tx.run("INSERT INTO audit_log (at, actor_id, actor_name, action, member_id, trip_id, details) "
           "VALUES (?, ?, ?, ?, ?, ?, ?)",
           tx.now, actor["id"] if actor else None, actor["name"] if actor else "server",
           action, member_id, trip_id, json.dumps(details))


def entries(tx, user, body):
    rows = tx.all("SELECT * FROM audit_log ORDER BY id DESC")
    return 200, {"entries": [
        {"at": clock.iso(row["at"]), "actor_id": row["actor_id"], "actor_name": row["actor_name"],
         "action": row["action"], "member_id": row["member_id"], "trip_id": row["trip_id"],
         "details": json.loads(row["details"])}
        for row in rows]}
