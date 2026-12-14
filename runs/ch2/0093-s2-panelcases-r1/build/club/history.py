"""The record of who did what, for settling disputes."""


def listing(ctx):
    rows = ctx.all(
        "SELECT log.*, a.name AS actor_name, m.name AS member_name, t.title AS trip_title"
        " FROM log LEFT JOIN members a ON a.id = log.actor_id"
        " LEFT JOIN members m ON m.id = log.member_id"
        " LEFT JOIN trips t ON t.id = log.trip_id ORDER BY log.id")
    return [{
        "at": r["at"], "at_local": ctx.when(r["at"]), "action": r["action"],
        "actor_id": r["actor_id"], "actor_name": r["actor_name"] or "automatic",
        "member_id": r["member_id"], "member_name": r["member_name"],
        "trip_id": r["trip_id"], "trip_title": r["trip_title"], "details": r["details"],
    } for r in rows]
