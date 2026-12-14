"""Mail that goes out because of the time, not because someone did something."""

from datetime import time, timedelta

from . import mail
from .clock import UK, stamp
from .fields import pounds

DIGEST_TIME = time(18, 0)  # UK time
OVERDUE_DAYS = 10


def run_due(db, now):
    """Safe to call as often as liked: each mail is recorded as done."""
    _daily_digest(db, now)
    _overdue_claims(db, now)


def _treasurers(db):
    return db.execute("SELECT * FROM members WHERE treasurer AND NOT removed").fetchall()


def _daily_digest(db, now):
    """Once a day. Days missed while the server was off are not made up."""
    local = now.astimezone(UK)
    if local.time() < DIGEST_TIME:
        return
    day = local.date().isoformat()
    if db.execute("SELECT 1 FROM digests WHERE day = ?", (day,)).fetchone():
        return
    db.execute("INSERT INTO digests (day) VALUES (?)", (day,))
    waiting = db.execute(
        "SELECT claims.*, members.name FROM claims JOIN members ON members.id = member_id"
        " WHERE status = 'submitted' ORDER BY submitted_at, claims.id").fetchall()
    if waiting:
        lines = [f"Claim {row['id']}: £{pounds(row['amount'])}, {row['name']}, "
                 f"{row['description']}" for row in waiting]
        for treasurer in _treasurers(db):
            mail.digest(db, treasurer, lines)


def _overdue_claims(db, now):
    """One reminder per claim, ever."""
    cutoff = stamp(now - timedelta(days=OVERDUE_DAYS))
    late = db.execute(
        "SELECT claims.*, members.name FROM claims JOIN members ON members.id = member_id"
        " WHERE status = 'approved' AND NOT overdue_sent AND approved_at <= ?",
        (cutoff,)).fetchall()
    for claim in late:
        for treasurer in _treasurers(db):
            mail.overdue(db, treasurer, claim, claim["name"], OVERDUE_DAYS)
        db.execute("UPDATE claims SET overdue_sent = 1 WHERE id = ?", (claim["id"],))
