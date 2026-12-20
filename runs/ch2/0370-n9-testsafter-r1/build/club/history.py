"""Who did what, and when, for GET /log."""
from . import times


def record(ctx, actor_id, action, trip_id=None, member_id=None):
    ctx.run("INSERT INTO log (at, actor_id, action, trip_id, member_id) VALUES (?, ?, ?, ?, ?)",
            times.store(ctx.now), actor_id, action, trip_id, member_id)


def entries(ctx):
    """Oldest first. People are named by their current email address."""
    rows = ctx.all(
        """SELECT log.*, a.email AS actor_email, m.email AS member_email
           FROM log
           LEFT JOIN members a ON a.id = log.actor_id
           LEFT JOIN members m ON m.id = log.member_id
           ORDER BY log.id""")
    return [{
        "at": row["at"],
        "by": row["actor_email"] or "Former member",
        "action": row["action"],
        "member": None if row["member_id"] is None else row["member_email"] or "Former member",
        "trip_id": row["trip_id"],
    } for row in rows]
