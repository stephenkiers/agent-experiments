"""Work done at set times: the daily digest and the overdue reminders.

run_due() is safe to call at any moment; what it has done is remembered in the
database, so nothing is sent twice, even across restarts.
"""
from datetime import datetime, time

from . import claims, members, messages
from .clock import UK, uk_date

DIGEST_TIME = time(18, 0)  # UK time


def run_due(conn, now):
    _digest(conn, now)
    _overdue(conn, now)


def _digest(conn, now):
    # If the server was off at 18:00 it catches up later the same day, not after.
    today = uk_date(now)
    if now < datetime.combine(today, DIGEST_TIME, UK):
        return
    if conn.execute("INSERT OR IGNORE INTO digest_days VALUES (?)",
                    (today.isoformat(),)).rowcount == 0:
        return
    waiting = claims.waiting(conn)
    if waiting:
        for treasurer in members.treasurers(conn):
            messages.digest(conn, treasurer, waiting)


def _overdue(conn, now):
    for claim in claims.newly_overdue(conn, now):
        for treasurer in members.treasurers(conn):
            messages.overdue(conn, treasurer, claim)
        conn.execute("UPDATE claims SET overdue_sent = 1 WHERE id = ?", (claim["id"],))
