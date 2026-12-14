"""The record of who did what and when, for settling disputes."""

from . import clock


def record(app, tx, actor, action, trip_id=None, member_id=None, detail=""):
    """`actor` is a member row, or None when the service acted by itself."""
    tx.execute(
        "INSERT INTO log (at, actor_id, action, trip_id, member_id, detail)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (clock.iso(app.clock.now()), actor["id"] if actor else None, action,
         trip_id, member_id, detail),
    )


def entries(app, tx, trip_id=None, member_id=None):
    rows = tx.execute(
        "SELECT log.*, a.name AS actor_name, m.name AS member_name, t.title AS trip_title"
        " FROM log LEFT JOIN members a ON a.id = log.actor_id"
        " LEFT JOIN members m ON m.id = log.member_id"
        " LEFT JOIN trips t ON t.id = log.trip_id"
        " WHERE (?1 IS NULL OR log.trip_id = ?1) AND (?2 IS NULL OR log.member_id = ?2)"
        " ORDER BY log.id",
        (trip_id, member_id),
    ).fetchall()
    return [{"at": row["at"],
             "at_local": app.config.local_time(clock.parse(row["at"])),
             "by": row["actor_id"], "by_name": row["actor_name"] or "automatic",
             "action": row["action"], "trip_id": row["trip_id"],
             "trip_title": row["trip_title"], "member_id": row["member_id"],
             "member_name": row["member_name"], "detail": row["detail"]} for row in rows]
