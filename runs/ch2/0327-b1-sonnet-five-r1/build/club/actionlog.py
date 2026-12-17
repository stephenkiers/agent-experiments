"""The organiser log: who did what, to whom, and when. Entries are only ever added.

Members are stored as ids and shown by their address at the time of reading, so
erasing someone removes their address from the log without altering any entry.
"""

from .clock import iso

# The agreed action names.
ACTIONS = frozenset((
    "member_added", "member_changed", "member_switched_off", "member_erased",
    "trip_created", "trip_changed", "trip_cancelled",
    "signup", "dropout", "accept", "guest_added", "guest_removed"))


def record(conn, now, action, actor_id, member_id=None, trip_id=None):
    """Add an entry, in the same transaction as the change it describes."""
    if action not in ACTIONS:
        raise ValueError(f"unknown action {action!r}")
    conn.execute(
        "INSERT INTO log (at, actor_id, action, member_id, trip_id) VALUES (?,?,?,?,?)",
        (iso(now), actor_id, action, member_id, trip_id))


def entries(conn):
    """Every entry, oldest first, in the shape GET /log returns."""
    # An erased member has no email_key. No id at all stays null.
    rows = conn.execute("""
        SELECT log.at, log.action, log.trip_id,
               CASE WHEN a.id IS NOT NULL AND a.email_key IS NULL
                    THEN a.name ELSE a.email END AS "by",
               CASE WHEN m.id IS NOT NULL AND m.email_key IS NULL
                    THEN m.name ELSE m.email END AS member
          FROM log
          LEFT JOIN members a ON a.id = log.actor_id
          LEFT JOIN members m ON m.id = log.member_id
         ORDER BY log.id""")
    return [{key: row[key] for key in ("at", "by", "action", "member", "trip_id")}
            for row in rows]
