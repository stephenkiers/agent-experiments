"""A dated record of who did what."""

import json

from . import clock

PAGE = 500


def record(app, db, actor, action, *, member_id=None, trip_id=None, **detail):
    """actor is the member who made the change, or None for the service itself."""
    db.execute(
        "INSERT INTO history (at, actor_id, action, member_id, trip_id, detail)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (clock.stamp(app.clock.now()), actor and actor["id"], action, member_id, trip_id,
         json.dumps(detail)),
    )


def show(db, *, member_id=None, trip_id=None, before=None):
    """The newest entries first, at most PAGE; `before` an id gives older ones."""
    rows = db.execute(
        "SELECT history.*, actor.name AS actor_name, subject.name AS member_name,"
        "       trips.title AS trip_title"
        "  FROM history"
        "  LEFT JOIN members AS actor ON actor.id = history.actor_id"
        "  LEFT JOIN members AS subject ON subject.id = history.member_id"
        "  LEFT JOIN trips ON trips.id = history.trip_id"
        " WHERE (:member IS NULL OR history.member_id = :member)"
        "   AND (:trip IS NULL OR history.trip_id = :trip)"
        "   AND (:before IS NULL OR history.id < :before)"
        " ORDER BY history.id DESC LIMIT :page",
        {"member": member_id, "trip": trip_id, "before": before, "page": PAGE},
    )
    return [{**row, "detail": json.loads(row["detail"])} for row in map(dict, rows)]
