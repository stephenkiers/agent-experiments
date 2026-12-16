"""The action log: who did what, to whom, and when. Entries are only ever added.

Call record() inside the transaction that makes the change. Only ids are
stored, and the addresses are looked up when the log is read, so that erasing a
member also removes their address from the log without rewriting it.
"""
from .clock import to_iso

ACTIONS = frozenset({
    "member_added", "member_changed", "member_switched_off", "member_erased",
    "trip_created", "trip_changed", "trip_cancelled",
    "signup", "dropout", "accept", "guest_added", "guest_removed",
})
ERASED = "Former member"


def record(db, now, actor_id, action, member_id=None, trip_id=None):
    if action not in ACTIONS:
        raise ValueError(f"unknown log action {action!r}")
    db.execute("INSERT INTO log (at, actor_id, action, member_id, trip_id) VALUES (?, ?, ?, ?, ?)",
               (to_iso(now), actor_id, action, member_id, trip_id))


def entries(db):
    """Oldest first. "by" and "member" are email addresses as they are now."""
    rows = db.execute(
        "SELECT log.at, log.action, log.trip_id, log.actor_id, log.member_id, "
        "actor.email AS by_email, target.email AS member_email "
        "FROM log LEFT JOIN members AS actor ON actor.id = log.actor_id "
        "LEFT JOIN members AS target ON target.id = log.member_id ORDER BY log.id")

    def who(member_id, email):
        return None if member_id is None else email or ERASED

    return [{"at": row["at"], "by": who(row["actor_id"], row["by_email"]), "action": row["action"],
             "member": who(row["member_id"], row["member_email"]), "trip_id": row["trip_id"]}
            for row in rows]
