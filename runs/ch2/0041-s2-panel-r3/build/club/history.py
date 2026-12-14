"""Reading the record of who did what, and when."""
import json

from .clock import iso


def entries(unit, trip_id=None, member_id=None):
    rows = unit.all(
        "SELECT l.*, a.name AS actor_name, m.name AS member_name, t.title AS trip_title"
        " FROM log l LEFT JOIN members a ON a.id=l.actor_id"
        " LEFT JOIN members m ON m.id=l.member_id LEFT JOIN trips t ON t.id=l.trip_id"
        " WHERE (? IS NULL OR l.trip_id=?) AND (? IS NULL OR l.member_id=?)"
        " ORDER BY l.id", trip_id, trip_id, member_id, member_id)
    return [{"at": iso(row["at"]),
             "at_local": unit.settings.local(row["at"]).strftime("%Y-%m-%d %H:%M"),
             "actor_id": row["actor_id"], "actor_name": row["actor_name"] or "system",
             "action": row["action"], "trip_id": row["trip_id"], "trip_title": row["trip_title"],
             "member_id": row["member_id"], "member_name": row["member_name"],
             "details": json.loads(row["details"])} for row in rows]
