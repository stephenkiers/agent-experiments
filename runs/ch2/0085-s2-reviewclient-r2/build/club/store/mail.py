"""The queue of emails."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from typing import List, Optional

from .. import clock
from ..models import MailKind, MailStatus, OutgoingMail, Page, QueuedMail


def _to_mail(row: sqlite3.Row) -> QueuedMail:
    message = OutgoingMail(row["recipient"], row["subject"], row["body"], MailKind(row["kind"]),
                           tuple(json.loads(row["reply_to"])))
    return QueuedMail(row["id"], row["key"], row["member_id"], row["trip_id"], message,
                      MailStatus(row["status"]), clock.parse(row["created_at"]), row["attempts"],
                      row["error"], row["first_failed_at"], row["last_attempt_at"])


def insert(conn: sqlite3.Connection, key: str, member_id: int, trip_id: Optional[int],
           message: OutgoingMail, now: datetime) -> None:
    """Queue an email, due now."""
    conn.execute(
        "INSERT INTO mail (key, recipient, member_id, trip_id, kind, subject, body, reply_to,"
        " status, created_at, next_attempt_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (key, message.to, member_id, trip_id, message.kind, message.subject, message.body,
         json.dumps(list(message.reply_to)), MailStatus.PENDING, clock.iso(now), clock.iso(now)))


def due(conn: sqlite3.Connection, now: datetime, after_id: int, limit: int) -> List[QueuedMail]:
    """A batch of pending emails due by `now`, after `after_id`."""
    rows = conn.execute(
        "SELECT * FROM mail WHERE status = ? AND next_attempt_at <= ? AND id > ?"
        " ORDER BY id LIMIT ?", (MailStatus.PENDING, clock.iso(now), after_id, limit))
    return [_to_mail(row) for row in rows]


def mark_dropped(conn: sqlite3.Connection, mail_id: int) -> None:
    """Never send this one."""
    conn.execute("UPDATE mail SET status = ?, body = '' WHERE id = ?",
                 (MailStatus.DROPPED, mail_id))


def drop_pending_reminders(conn: sqlite3.Connection, trip_id: int, member_id: int) -> None:
    """Cancel a member's unsent reminders for a trip."""
    conn.execute(
        "UPDATE mail SET status = ? WHERE kind = ? AND status = ? AND trip_id = ? AND member_id = ?",
        (MailStatus.DROPPED, MailKind.REMINDER, MailStatus.PENDING, trip_id, member_id))


def mark_sent(conn: sqlite3.Connection, mail_id: int, now: datetime) -> None:
    # A sent login email holds a working link, so its text is not kept.
    """Record a successful send."""
    conn.execute(
        "UPDATE mail SET status = ?, last_attempt_at = ?,"
        " body = CASE WHEN kind = ? THEN '' ELSE body END WHERE id = ?",
        (MailStatus.SENT, clock.iso(now), MailKind.LOGIN, mail_id))


def mark_failure(conn: sqlite3.Connection, mail_id: int, status: MailStatus, attempts: int,
                 error: str, next_attempt: datetime, now: datetime) -> None:
    """Record a failed attempt and when to retry."""
    conn.execute(
        "UPDATE mail SET status = ?, attempts = ?, error = ?, next_attempt_at = ?,"
        " first_failed_at = COALESCE(first_failed_at, ?), last_attempt_at = ? WHERE id = ?",
        (status, attempts, error, clock.iso(next_attempt), clock.iso(now), clock.iso(now), mail_id))


def failures(conn: sqlite3.Connection, which: Page) -> List[QueuedMail]:
    """Unsent emails that have failed: a page counted from the newest, listed oldest first."""
    rows = conn.execute(
        "SELECT * FROM mail WHERE error IS NOT NULL AND status IN (?, ?)"
        " ORDER BY id DESC LIMIT ? OFFSET ?",
        (MailStatus.PENDING, MailStatus.FAILED, which.limit, which.offset))
    return [_to_mail(row) for row in rows][::-1]


def delete_older_than(conn: sqlite3.Connection, cutoff: datetime) -> None:
    """Forget finished emails. Ones still being retried are kept."""
    conn.execute("DELETE FROM mail WHERE status != ? AND created_at < ?",
                 (MailStatus.PENDING, clock.iso(cutoff)))
