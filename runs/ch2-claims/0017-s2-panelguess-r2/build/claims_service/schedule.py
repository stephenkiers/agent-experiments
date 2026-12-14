"""Timed work: the daily list and the overdue reminder.

``run_due`` is safe to call at any moment; what has been sent is recorded, so
work missed while the service was off is picked up when it next runs.
"""

from datetime import timedelta

from . import claims, mail, members
from .clock import UK, parse

DIGEST_HOUR = 18  # UK time
OVERDUE_AFTER = timedelta(days=10)


def run_due(ctx):
    _daily_digest(ctx)
    _overdue_reminders(ctx)


def _daily_digest(ctx):
    # Only ever today's list: a day that was missed altogether is not made up.
    if ctx.now.astimezone(UK).hour < DIGEST_HOUR:
        return
    today = ctx.today.isoformat()
    if ctx.db.execute("SELECT 1 FROM digest_days WHERE day = ?", (today,)).fetchone():
        return
    ctx.db.execute("INSERT INTO digest_days VALUES (?)", (today,))

    waiting = ctx.db.execute(
        "SELECT * FROM claims WHERE status = ? ORDER BY id", (claims.SUBMITTED,)
    ).fetchall()
    if not waiting:
        return
    lines = []
    for claim in waiting:
        owner = members.display_name(members.by_id(ctx, claim["member_id"]))
        lines.append(f"Claim {claim['id']}, {owner}: {claims.summary(claim)}")
    body = "Claims waiting for a decision:\n\n" + "\n".join(lines)
    for treasurer in members.treasurers(ctx):
        mail.queue(ctx, treasurer, "digest", f"Claims waiting: {len(waiting)}", body)


def _overdue_reminders(ctx):
    unpaid = ctx.db.execute(
        "SELECT * FROM claims WHERE status = ? AND overdue_sent = 0 ORDER BY id", (claims.APPROVED,)
    ).fetchall()
    for claim in unpaid:
        if ctx.now - parse(claim["approved_at"]) < OVERDUE_AFTER:
            continue
        recipients = [t for t in members.treasurers(ctx) if t["id"] != claim["member_id"]]
        if not recipients:
            continue  # try again once there is someone to tell
        owner = members.display_name(members.by_id(ctx, claim["member_id"]))
        body = (
            f"Claim {claim['id']} from {owner} was approved 10 days ago and is not marked "
            f"as paid: {claims.summary(claim)}."
        )
        for treasurer in recipients:
            mail.queue(ctx, treasurer, "overdue", f"Claim {claim['id']} is still not paid", body)
        ctx.db.execute("UPDATE claims SET overdue_sent = 1 WHERE id = ?", (claim["id"],))
