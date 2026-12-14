"""What organisers can look back at: the activity log and mail that failed."""
from .clock import iso, local_text


def activity(op, trip_id=None, member_id=None):
    rows = op.all(
        "SELECT l.*, a.name AS actor_name, m.name AS member_name, t.title AS trip_title"
        " FROM log l LEFT JOIN members a ON a.id=l.actor_id"
        " LEFT JOIN members m ON m.id=l.member_id LEFT JOIN trips t ON t.id=l.trip_id"
        " WHERE (?1 IS NULL OR l.trip_id=?1) AND (?2 IS NULL OR l.member_id=?2)"
        " ORDER BY l.id", trip_id, member_id)
    return {"log": [
        {"at": iso(r["at"]), "at_local": local_text(r["at"], op.config.zone),
         "actor_id": r["actor_id"], "actor": r["actor_name"] or "automatic",
         "action": r["action"], "trip_id": r["trip_id"], "trip": r["trip_title"],
         "member_id": r["member_id"], "member": r["member_name"], "detail": r["detail"]}
        for r in rows]}


def mail_failures(op):
    """Mail not yet delivered.  Bodies are left out: they can hold login links."""
    rows = op.all(
        "SELECT q.*, m.email, m.name FROM mail q JOIN members m ON m.id=q.member_id"
        " WHERE q.first_failed IS NOT NULL AND q.status IN ('pending', 'abandoned')"
        " ORDER BY q.id")
    return {"failures": [
        {"to": r["email"], "member_id": r["member_id"], "name": r["name"],
         "subject": r["subject"], "kind": r["kind"], "trip_id": r["trip_id"],
         "first_failed_at": iso(r["first_failed"]),
         "first_failed_at_local": local_text(r["first_failed"], op.config.zone),
         "attempts": r["attempts"], "error": r["last_error"],
         "will_retry": r["status"] == "pending"}
        for r in rows]}
