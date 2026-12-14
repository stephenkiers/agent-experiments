"""Mail that goes out at a set time: the daily digest and overdue payments."""
from datetime import datetime, time, timedelta

from . import mail, members
from .common import UK, pounds, stamp, uk_date

DIGEST_TIME = time(18, 0)  # UK time
OVERDUE_AFTER = timedelta(days=10)


def run_due(db, now):
    """Queue whatever has fallen due. Safe to call as often as you like."""
    _digest(db, now)
    _overdue(db, now)


def _line(claim):
    return (f"Claim {claim['id']}: £{pounds(claim['amount'])} to {claim['name']}, "
            f"{claim['description']}")


def _claims(db, condition, *values):
    return db.execute("SELECT claims.*, members.name FROM claims JOIN members "
                      f"ON members.id = member_id WHERE {condition} ORDER BY claims.id",
                      values).fetchall()


def _digest(db, now):
    day = uk_date(now)
    if now < datetime.combine(day, DIGEST_TIME, UK):
        day -= timedelta(days=1)
    # The latest 18:00 that has passed. If the server was off then, it is caught up now.
    slot = stamp(datetime.combine(day, DIGEST_TIME, UK))
    last = db.execute("SELECT value FROM state WHERE name = 'digest'").fetchone()
    if last and last[0] == slot:
        return
    db.execute("REPLACE INTO state VALUES ('digest', ?)", (slot,))
    waiting = _claims(db, "status = 'submitted'")
    if not any(c["waiting_since"] <= slot for c in waiting):
        return
    listing = "\n".join(_line(c) for c in waiting)
    for treasurer in members.treasurers(db):
        mail.queue(db, treasurer["email"], "digest", f"Claims waiting: {len(waiting)}",
                   f"These claims are waiting for a decision:\n\n{listing}\n")


def _overdue(db, now):
    late = _claims(db, "status = 'approved' AND NOT overdue_told AND approved_at <= ?",
                   stamp(now - OVERDUE_AFTER))
    for claim in late:
        for treasurer in members.treasurers(db):
            mail.queue(db, treasurer["email"], "overdue", f"Claim {claim['id']} not yet paid",
                       f"Approved {OVERDUE_AFTER.days} days ago or more and still not paid:"
                       f"\n\n{_line(claim)}\n")
        db.execute("UPDATE claims SET overdue_told = 1 WHERE id = ?", (claim["id"],))
