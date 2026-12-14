"""Timed work: the daily digest and the notice for approved claims left unpaid."""

from datetime import timedelta

from . import claims, members, notices
from .clock import UK

DIGEST_HOUR = 18  # UK time
OVERDUE_AFTER = timedelta(days=10)


def run_due(app):
    """Do whatever is due. Safe to call at any time: each job happens once."""
    now = app.clock.now()
    _digest(app, now)
    _overdue(app, now)


def _digest(app, now):
    """Once a day from 18:00. A day is skipped if the service is off until midnight."""
    local = now.astimezone(UK)
    day = local.date().isoformat()
    if local.hour < DIGEST_HOUR or app.db.one("SELECT 1 FROM digest_days WHERE day = ?", day):
        return
    app.db.run("INSERT INTO digest_days VALUES (?)", day)
    waiting = [
        (
            claim,
            members.find(app.db, claim["member_id"])["name"],
            {r["member_id"] for r in app.db.all(
                "SELECT member_id FROM approvals WHERE claim_id = ?", claim["id"])},
        )
        for claim in app.db.all("SELECT * FROM claims WHERE status = 'submitted' ORDER BY seq")
    ]
    if waiting:
        for treasurer in members.active_treasurers(app.db):
            notices.digest(app.mailer, treasurer, waiting)


def _overdue(app, now):
    for claim in claims.approved_before(app.db, now - OVERDUE_AFTER):
        name = members.find(app.db, claim["member_id"])["name"]
        for treasurer in members.active_treasurers(app.db):
            notices.overdue(app.mailer, treasurer, claim, name)
        app.db.run("UPDATE claims SET overdue_notified = 1 WHERE id = ?", claim["id"])
