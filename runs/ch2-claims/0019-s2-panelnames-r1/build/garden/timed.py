"""Things that happen because of the time: the 18:00 digest and overdue reminders."""
from datetime import timedelta

from . import claims, fields, members
from .clock import UK, stamp

DIGEST_HOUR = 18            # UK time
OVERDUE_AFTER = timedelta(days=10)


def run_due(work):
    _digest(work)
    _overdue(work)


def _line(work, claim):
    name = members.find(work, claim["member_id"])["name"]
    description = " ".join(claim["description"].split())
    return f"{claim['id']}  {name}  £{fields.pounds(claim['amount'])}  {description}"


def _digest(work):
    """Once per UK day. A day the service slept through entirely is skipped."""
    local = work.now.astimezone(UK)
    if local.hour < DIGEST_HOUR:
        return
    today = local.date().isoformat()
    if not work.db.execute("INSERT OR IGNORE INTO digest_days VALUES (?)", (today,)).rowcount:
        return
    waiting = claims.oldest_first(work, "status = 'submitted'")
    if not waiting:
        return
    lines = [_line(work, claim)
             + ("  (has one approval)" if claims.approvals(work, claim["id"]) else "")
             for claim in waiting]
    body = "Claims waiting for a decision:\n\n" + "\n".join(lines) + "\n"
    for treasurer in members.treasurers(work):
        work.send(treasurer["email"], f"Garden claims waiting: {len(waiting)}", body, "digest")


def _overdue(work):
    late = claims.oldest_first(
        work, "status = 'approved' AND overdue_sent = 0 AND approved_at <= ?",
        (stamp(work.now - OVERDUE_AFTER),))
    for claim in late:
        for treasurer in members.treasurers(work):
            work.send(treasurer["email"], f"Claim {claim['id']} is approved but not paid",
                      "This claim was approved 10 or more days ago and is not marked paid:\n\n"
                      f"{_line(work, claim)}\n", "overdue")
        work.db.execute("UPDATE claims SET overdue_sent = 1 WHERE id = ?", (claim["id"],))
