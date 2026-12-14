"""The log organisers read to check who did what, and when."""
import json

from .db import insert


def record(app, conn, action, actor=None, member_id=None, trip_id=None, **details):
    """actor is the member who did it, or None if the service did it itself."""
    insert(conn, "log", at=app.clock.now(), action=action,
           actor_id=actor["id"] if actor else None,
           member_id=member_id, trip_id=trip_id, details=json.dumps(details))


def entries(app, conn):
    rows = conn.execute("""
        SELECT log.*, actor.name AS actor_name, member.name AS member_name,
               trips.title AS trip_title
          FROM log
          LEFT JOIN members actor ON actor.id = log.actor_id
          LEFT JOIN members member ON member.id = log.member_id
          LEFT JOIN trips ON trips.id = log.trip_id
         ORDER BY log.id""")
    return [dict(row, details=json.loads(row["details"]),
                 at_local=app.settings.short(row["at"])) for row in rows]
