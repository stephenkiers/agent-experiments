"""Work done at set times: the daily digest and chasing unpaid claims.

`run_due` is called a few times a second. Each job records what it has done, so
calling it again, or after a restart, sends nothing twice.
"""
from datetime import datetime, timezone

from . import mail, members, rules
from .clock import UK, uk_date

DIGEST_HOUR = 18  # UK time
OVERDUE_AFTER = 10 * 24 * 3600


def run_due(app):
    with app.transaction() as db:
        now = app.clock.now()
        _digest(db, now)
        _chase_overdue(db, now)


def _digest(db, now):
    local = now.astimezone(UK)
    day = local.date().isoformat()
    if local.hour < DIGEST_HOUR:
        return
    if db.execute("SELECT 1 FROM digest_days WHERE day = ?", (day,)).fetchone():
        return
    db.execute("INSERT INTO digest_days (day) VALUES (?)", (day,))
    waiting = db.execute(
        "SELECT c.*, m.name FROM claims c JOIN members m ON m.id = c.member_id "
        "WHERE c.status = 'submitted' ORDER BY c.id").fetchall()
    if not waiting:
        return
    lines = [f"Claim {c['id']}: {c['name']}, £{rules.pounds(c['amount'])}, "
             f"{c['category']}, spent {c['spent_on']}: {c['description']}" for c in waiting]
    for treasurer in members.treasurers(db):
        mail.queue(db, treasurer["email"], f"Garden claims waiting: {len(waiting)}",
                   "These claims are waiting for a decision:\n\n" + "\n".join(lines), "digest")


def _chase_overdue(db, now):
    overdue = db.execute(
        "SELECT c.*, m.name FROM claims c JOIN members m ON m.id = c.member_id "
        "WHERE c.status = 'approved' AND NOT c.overdue_sent AND c.approved_at <= ? "
        "ORDER BY c.id", (now.timestamp() - OVERDUE_AFTER,)).fetchall()
    for claim in overdue:
        approved = uk_date(datetime.fromtimestamp(claim["approved_at"], timezone.utc))
        for treasurer in members.treasurers(db):
            mail.queue(db, treasurer["email"], f"Claim {claim['id']} is approved but not paid",
                       f"Claim {claim['id']} from {claim['name']} for "
                       f"£{rules.pounds(claim['amount'])} ({claim['description']}) was approved "
                       f"on {approved.isoformat()} and has not been marked as paid.", "overdue")
        db.execute("UPDATE claims SET overdue_sent = 1 WHERE id = ?", (claim["id"],))
