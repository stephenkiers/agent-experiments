"""Who did what, and when."""
import json

from . import clock


def record(ctx, actor_id, action, *, trip_id=None, member_id=None, guest_name=None, **details):
    ctx.run(
        "INSERT INTO log (at, actor_id, action, trip_id, member_id, guest_name, details)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        ctx.now, actor_id, action, trip_id, member_id, guest_name, json.dumps(details),
    )


def entries(ctx):
    rows = ctx.all(
        "SELECT log.*, a.name AS actor_name, m.name AS member_name, t.title AS trip_title"
        " FROM log LEFT JOIN members a ON a.id = log.actor_id"
        " LEFT JOIN members m ON m.id = log.member_id"
        " LEFT JOIN trips t ON t.id = log.trip_id ORDER BY log.id"
    )
    keys = ("actor_id", "actor_name", "action", "trip_id", "trip_title", "member_id",
            "member_name", "guest_name")
    return [
        {"at": clock.to_iso(row["at"]), **{key: row[key] for key in keys},
         "details": json.loads(row["details"])}
        for row in rows
    ]
