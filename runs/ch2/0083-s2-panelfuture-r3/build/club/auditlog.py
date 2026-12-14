"""The organiser log. Entries are only ever added.

Entries hold member ids, never names or other personal details, so that erasing
a member also removes them from the log.
"""
import json

from . import clock


def record(app, actor, action, trip_id=None, member_id=None, **details):
    """`actor` is the member who did it, or None when the service did."""
    app.db.insert("log", at=clock.iso(app.clock.now()),
                  actor_id=actor["id"] if actor else None, action=action,
                  trip_id=trip_id, member_id=member_id, details=json.dumps(details))


def entries(app):
    names = {row["id"]: row["name"] for row in app.db.all("SELECT id, name FROM members")}
    titles = {row["id"]: row["title"] for row in app.db.all("SELECT id, title FROM trips")}
    return [{
        "id": row["id"],
        "at": row["at"],
        "at_local": clock.show(clock.parse(row["at"]), app.config.tz),
        "action": row["action"],
        "actor_id": row["actor_id"],
        "actor_name": names.get(row["actor_id"], "automatic"),
        "trip_id": row["trip_id"],
        "trip_title": titles.get(row["trip_id"]),
        "member_id": row["member_id"],
        "member_name": names.get(row["member_id"]),
        "details": json.loads(row["details"]),
    } for row in app.db.all("SELECT * FROM log ORDER BY id")]
