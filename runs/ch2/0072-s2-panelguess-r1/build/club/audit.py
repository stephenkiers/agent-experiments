"""The record organisers read at GET /log. It can only be added to."""

SYSTEM = {"id": None, "name": "(automatic)"}


def record(app, actor, action, trip_id=None, member_id=None, detail=""):
    app.db.run(
        "INSERT INTO log (at, actor_id, actor_name, action, trip_id, member_id, detail)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        app.clock.now(), actor["id"], actor["name"], action, trip_id, member_id, detail)


def entries(app):
    rows = app.db.all(
        "SELECT log.*, members.name AS member_name, trips.title AS trip_title FROM log"
        " LEFT JOIN members ON members.id = log.member_id"
        " LEFT JOIN trips ON trips.id = log.trip_id ORDER BY log.id")
    return [{
        "at": app.iso(row["at"]), "at_local": app.times.short(row["at"]),
        "actor_id": row["actor_id"], "actor_name": row["actor_name"], "action": row["action"],
        "trip_id": row["trip_id"], "trip_title": row["trip_title"],
        "member_id": row["member_id"], "member_name": row["member_name"],
        "detail": row["detail"],
    } for row in rows]
