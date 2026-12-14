"""Work done at a set time: the evening digest and the overdue reminder.

`run_due` is safe to call as often as you like, and catches up on anything
missed while the server was stopped.
"""

from datetime import timedelta

from . import claim_store, members, messages
from .clock import format_time, uk_date, uk_time_on

DIGEST_HOUR = 18  # UK time
OVERDUE_AFTER = timedelta(days=10)


def _last_digest_day(now):
    """The most recent day whose 18:00 has arrived."""
    today = uk_date(now)
    return today if now >= uk_time_on(today, DIGEST_HOUR) else today - timedelta(days=1)


def start(app):
    """On the first ever start there is no earlier digest to catch up on."""
    app.db.run(
        "INSERT OR IGNORE INTO notes VALUES ('digest_day', ?)",
        _last_digest_day(app.clock.now()).isoformat(),
    )


def run_due(app):
    now = app.clock.now()
    _send_digest(app, now)
    _send_overdue(app, now)


def _send_digest(app, now):
    day = _last_digest_day(now).isoformat()
    if day <= app.db.one("SELECT value FROM notes WHERE name = 'digest_day'")["value"]:
        return
    app.db.run("UPDATE notes SET value = ? WHERE name = 'digest_day'", day)
    waiting = claim_store.select(app.db, status="submitted")
    if waiting:
        for treasurer in members.treasurers(app.db):
            messages.digest(app.mailer, treasurer, waiting)


def _send_overdue(app, now):
    overdue = app.db.all(
        "SELECT * FROM claims WHERE status = 'approved' AND NOT overdue_notified "
        "AND approved_at <= ? ORDER BY seq",
        format_time(now - OVERDUE_AFTER),
    )
    for claim in overdue:
        app.db.run("UPDATE claims SET overdue_notified = 1 WHERE id = ?", claim["id"])
        for treasurer in members.treasurers(app.db):
            messages.overdue(app.mailer, treasurer, claim)
