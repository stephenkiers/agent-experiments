"""Work done because a time has come: the daily digest and overdue warnings.

run_due() is safe to call as often as you like; what has been sent is recorded.
"""

from datetime import datetime, time, timedelta

from . import claims, mail, members
from .clock import UK, stamp

DIGEST_AT = time(18, 0)  # UK time
OVERDUE_AFTER = timedelta(days=10)


def run_due(app):
    now = app.clock.now()
    _digest(app, now)
    _overdue(app, now)


def _digest(app, now):
    local = now.astimezone(UK)
    # The day of the most recent 18:00. After a gap only that one is sent.
    due = local.date() if local.time() >= DIGEST_AT else local.date() - timedelta(days=1)
    row = app.db.execute("SELECT value FROM state WHERE key = 'digest'").fetchone()
    last = row["value"] if row else None
    if last == due.isoformat():
        return
    app.db.execute("INSERT OR REPLACE INTO state VALUES ('digest', ?)", (due.isoformat(),))
    # Nothing is sent on a brand new database, or if the clock has gone backwards.
    if last is None or last > due.isoformat():
        return
    waiting = claims.waiting(app.db)
    if not waiting:
        return
    listing = "\n".join(claims.summary(claim) for claim in waiting)
    for treasurer in members.treasurers(app.db):
        mail.queue(app.db, treasurer["email"], "digest",
                   f"{len(waiting)} claim(s) waiting for a decision",
                   f"Waiting for a decision on {datetime.combine(due, DIGEST_AT):%d %B}:"
                   f"\n\n{listing}\n")


def _overdue(app, now):
    late = app.db.execute(
        "SELECT claims.*, members.name FROM claims JOIN members ON members.id = claims.member_id"
        " WHERE status = 'approved' AND NOT overdue_sent AND approved_at <= ?"
        " ORDER BY claims.id", (stamp(now - OVERDUE_AFTER),)).fetchall()
    for claim in late:
        for treasurer in members.treasurers(app.db):
            mail.queue(app.db, treasurer["email"], "overdue",
                       f"Claim {claim['id']} is approved but not paid",
                       f"Approved 10 days ago or more and still not marked as paid:\n\n"
                       f"{claims.summary(claim)}\n")
        app.db.execute("UPDATE claims SET overdue_sent = 1 WHERE id = ?", (claim["id"],))
