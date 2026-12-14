"""Work done at set times: the daily digest and overdue reminders.

`run_due` is safe to call at any moment. It is called every half second, and
before each request, so anything missed while the server was off is sent as
soon as it starts again.
"""

from datetime import date, timedelta

from . import mail, members
from .claims import all_rows
from .clock import UK, format_time
from .money import format_pounds

DIGEST_HOUR = 18  # UK time
OVERDUE_AFTER = timedelta(days=10)


def run_due(app, conn):
    now = app.clock.now()
    _daily_digest(conn, now)
    _overdue_reminders(conn, now)


def _describe(conn, row):
    owner = conn.execute("SELECT name FROM members WHERE id = ?", (row["member_id"],)).fetchone()
    return (
        f"{row['id']}: {owner['name']}, £{format_pounds(row['amount_pence'])}, "
        f"spent {row['spent_on']}, {row['description']}"
    )


def _daily_digest(conn, now):
    local = now.astimezone(UK)
    # The most recent day whose 18:00 has passed.
    due = local.date() if local.hour >= DIGEST_HOUR else local.date() - timedelta(days=1)
    row = conn.execute("SELECT value FROM state WHERE key = 'digest_done'").fetchone()
    done = date.fromisoformat(row["value"]) if row else None
    if done == due:
        return
    conn.execute("INSERT OR REPLACE INTO state VALUES ('digest_done', ?)", (due.isoformat(),))
    # Nothing is owed on the first start, or if the clock has been set back.
    if done is None or done > due:
        return

    waiting = [r for r in all_rows(conn) if r["status"] == "submitted"]
    if not waiting:
        return
    lines = []
    for claim in waiting:
        approved_once = conn.execute(
            "SELECT 1 FROM approvals WHERE claim_seq = ?", (claim["seq"],)
        ).fetchone()
        note = " (has its first approval)" if approved_once else ""
        lines.append(_describe(conn, claim) + note)
    for treasurer in members.treasurers(conn):
        mail.queue(
            conn,
            treasurer["email"],
            "digest",
            f"Claims waiting for a decision: {len(waiting)}",
            "These claims are waiting:\n\n" + "\n".join(lines) + "\n",
        )


def _overdue_reminders(conn, now):
    """One reminder per claim, ever, even if it is approved a second time."""
    overdue = conn.execute(
        "SELECT * FROM claims WHERE status = 'approved' AND NOT overdue_sent AND approved_at <= ? "
        "ORDER BY approved_at, seq",
        (format_time(now - OVERDUE_AFTER),),
    ).fetchall()
    for claim in overdue:
        for treasurer in members.treasurers(conn):
            mail.queue(
                conn,
                treasurer["email"],
                "overdue",
                f"Claim {claim['id']} approved but not paid",
                f"This claim was approved 10 days ago and is not yet paid:\n\n"
                f"{_describe(conn, claim)}\n",
            )
        conn.execute("UPDATE claims SET overdue_sent = 1 WHERE seq = ?", (claim["seq"],))
