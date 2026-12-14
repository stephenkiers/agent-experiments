"""All the SQL. Nothing here decides anything; the rules live in the other modules.

A Store only exists inside `Database.transaction()`. Every method may raise
sqlite3.Error and nothing else.
"""

from __future__ import annotations

import sqlite3
from typing import Iterator, List, Optional

from . import limits
from .models import (
    Attendee,
    Booking,
    HistoryEntry,
    MailKind,
    MailState,
    Member,
    QueuedMail,
    Status,
    Trip,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    organiser INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    starts_at INTEGER NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS trip_contacts (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
-- id order is the order of the waiting list.
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guest_name TEXT,
    UNIQUE (trip_id, member_id)
);
-- A row here means that mail has been queued for that date, so never again.
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    starts_at INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id, starts_at)
);
CREATE TABLE IF NOT EXISTS empty_place_alerts (
    trip_id INTEGER NOT NULL,
    starts_at INTEGER NOT NULL,
    PRIMARY KEY (trip_id, starts_at)
);
-- Mail not yet delivered. Delivered mail is deleted.
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT NOT NULL,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    kind TEXT NOT NULL,
    reply_to TEXT,
    template_values TEXT,
    member_id INTEGER,
    trip_id INTEGER,
    expires_at INTEGER NOT NULL,
    next_try INTEGER NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    state TEXT NOT NULL DEFAULT 'queued',
    withdrawn INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at INTEGER NOT NULL,
    actor_id INTEGER,
    action TEXT NOT NULL,
    trip_id INTEGER,
    member_id INTEGER,
    details TEXT NOT NULL DEFAULT ''
);
"""


def _member(row: sqlite3.Row) -> Member:
    return Member(row["id"], row["email"], row["name"], row["phone"],
                  bool(row["organiser"]), bool(row["active"]))


def _trip(row: sqlite3.Row) -> Trip:
    return Trip(row["id"], row["title"], row["description"], row["starts_at"],
                row["places"], bool(row["cancelled"]))


def _booking(row: sqlite3.Row) -> Booking:
    return Booking(row["booking_id"], row["trip_id"], row["member_id"],
                   Status(row["status"]), row["guest_name"])


def _mail(row: sqlite3.Row) -> QueuedMail:
    return QueuedMail(
        row["id"], row["key"], row["recipient"], row["subject"], row["body"], MailKind(row["kind"]),
        row["reply_to"], row["template_values"], row["member_id"], row["trip_id"], row["expires_at"],
        row["attempts"], row["error"], MailState(row["state"]), bool(row["withdrawn"]),
    )


_BOOKING_COLUMNS = "b.id AS booking_id, b.trip_id, b.member_id, b.status, b.guest_name"


class Store:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def _run(self, sql: str, *args: object) -> sqlite3.Cursor:
        return self._conn.execute(sql, args)

    def _rows(self, sql: str, *args: object) -> List[sqlite3.Row]:
        return self._conn.execute(sql, args).fetchall()

    def _row(self, sql: str, *args: object) -> Optional[sqlite3.Row]:
        row: Optional[sqlite3.Row] = self._conn.execute(sql, args).fetchone()
        return row

    def _count(self, sql: str, *args: object) -> int:
        return int(self._conn.execute(sql, args).fetchone()[0])

    # Members

    def member(self, member_id: int) -> Optional[Member]:
        """Including removed members."""
        row = self._row("SELECT * FROM members WHERE id = ?", member_id)
        return _member(row) if row else None

    def member_by_key(self, email_key: str) -> Optional[Member]:
        row = self._row("SELECT * FROM members WHERE email_key = ?", email_key)
        return _member(row) if row else None

    def member_by_email(self, email: str) -> Optional[Member]:
        row = self._row("SELECT * FROM members WHERE email = ? LIMIT 1", email)
        return _member(row) if row else None

    def active_members(self, limit: int, offset: int) -> List[Member]:
        rows = self._rows("SELECT * FROM members WHERE active ORDER BY name, id LIMIT ? OFFSET ?",
                          limit, offset)
        return [_member(row) for row in rows]

    def member_count(self) -> int:
        return self._count("SELECT COUNT(*) FROM members")

    def has_organiser(self, besides: int = 0) -> bool:
        return self._row("SELECT 1 FROM members WHERE active AND organiser AND id != ? LIMIT 1",
                         besides) is not None

    def insert_member(self, email: str, email_key: str, name: str, phone: str, organiser: bool) -> int:
        cursor = self._run(
            "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?,?,?,?,?)",
            email, email_key, name, phone, organiser,
        )
        return int(cursor.lastrowid or 0)

    def save_member(self, member: Member, email_key: str) -> None:
        self._run(
            "UPDATE members SET email=?, email_key=?, name=?, phone=?, organiser=?, active=? WHERE id=?",
            member.email, email_key, member.name, member.phone, member.organiser, member.active, member.id,
        )

    # Trips and their contacts

    def trip(self, trip_id: int) -> Optional[Trip]:
        row = self._row("SELECT * FROM trips WHERE id = ?", trip_id)
        return _trip(row) if row else None

    def insert_trip(self, title: str, description: str, starts_at: int, places: int) -> int:
        cursor = self._run("INSERT INTO trips (title, description, starts_at, places) VALUES (?,?,?,?)",
                           title, description, starts_at, places)
        return int(cursor.lastrowid or 0)

    def save_trip(self, trip: Trip) -> None:
        self._run(
            "UPDATE trips SET title=?, description=?, starts_at=?, places=?, cancelled=? WHERE id=?",
            trip.title, trip.description, trip.starts_at, trip.places, trip.cancelled, trip.id,
        )

    def trips(self, after: Optional[int], limit: int, offset: int) -> List[Trip]:
        """Soonest first. `after` None means past ones too."""
        rows = self._rows(
            """SELECT * FROM trips WHERE ?1 IS NULL OR starts_at > ?1
               ORDER BY starts_at, id LIMIT ?2 OFFSET ?3""",
            after, limit, offset,
        )
        return [_trip(row) for row in rows]

    def open_trips(self, now: int) -> Iterator[Trip]:
        """Every trip that is neither cancelled nor started, read a page at a time."""
        last = 0
        while True:
            rows = self._rows(
                "SELECT * FROM trips WHERE NOT cancelled AND starts_at > ? AND id > ? ORDER BY id LIMIT ?",
                now, last, limits.TRIPS_PAGE,
            )
            for row in rows:
                yield _trip(row)
            if len(rows) < limits.TRIPS_PAGE:
                return
            last = rows[-1]["id"]

    def contacts(self, trip_id: int) -> List[Member]:
        """The trip's contacts who are still organisers."""
        rows = self._rows(
            """SELECT m.* FROM trip_contacts c JOIN members m ON m.id = c.member_id
               WHERE c.trip_id = ? AND m.active AND m.organiser ORDER BY m.id LIMIT ?""",
            trip_id, limits.MAX_CONTACTS,
        )
        return [_member(row) for row in rows]

    def set_contacts(self, trip_id: int, member_ids: List[int]) -> None:
        self._run("DELETE FROM trip_contacts WHERE trip_id = ?", trip_id)
        for member_id in set(member_ids):
            self._run("INSERT INTO trip_contacts VALUES (?,?)", trip_id, member_id)

    def stop_being_contact(self, member_id: int) -> None:
        self._run("DELETE FROM trip_contacts WHERE member_id = ?", member_id)

    # Bookings

    def booking(self, trip_id: int, member_id: int) -> Optional[Booking]:
        row = self._row(
            f"SELECT {_BOOKING_COLUMNS} FROM bookings b WHERE trip_id = ? AND member_id = ?",
            trip_id, member_id,
        )
        return _booking(row) if row else None

    def attendees(self, trip_id: int, status: Optional[Status] = None) -> List[Attendee]:
        """In the order they booked."""
        wanted = status.value if status else None
        rows = self._rows(
            f"""SELECT {_BOOKING_COLUMNS}, m.* FROM bookings b JOIN members m ON m.id = b.member_id
                WHERE b.trip_id = ?1 AND (?2 IS NULL OR b.status = ?2) ORDER BY b.id LIMIT ?3""",
            trip_id, wanted, limits.MAX_MEMBERS,
        )
        return [Attendee(_booking(row), _member(row)) for row in rows]

    def add_booking(self, trip_id: int, member_id: int, status: Status, guest_name: Optional[str]) -> None:
        self._run("INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?,?,?,?)",
                  trip_id, member_id, status.value, guest_name)

    def set_status(self, booking_id: int, status: Status) -> None:
        self._run("UPDATE bookings SET status = ? WHERE id = ?", status.value, booking_id)

    def set_guest(self, booking_id: int, guest_name: Optional[str]) -> None:
        self._run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest_name, booking_id)

    def delete_booking(self, trip_id: int, member_id: int) -> None:
        self._run("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)

    # Once-only markers

    def unreminded(self, trip: Trip, limit: int) -> List[Attendee]:
        """Active members with a place who have had no reminder for this date."""
        rows = self._rows(
            f"""SELECT {_BOOKING_COLUMNS}, m.* FROM bookings b JOIN members m ON m.id = b.member_id
                WHERE b.trip_id = ?1 AND b.status = 'going' AND m.active
                  AND NOT EXISTS (SELECT 1 FROM reminders r
                                  WHERE r.trip_id = ?1 AND r.member_id = m.id AND r.starts_at = ?2)
                ORDER BY b.id LIMIT ?3""",
            trip.id, trip.starts_at, limit,
        )
        return [Attendee(_booking(row), _member(row)) for row in rows]

    def mark_reminded(self, trip: Trip, member_id: int) -> None:
        self._run("INSERT INTO reminders VALUES (?,?,?)", trip.id, member_id, trip.starts_at)

    def forget_reminder(self, trip_id: int, member_id: int) -> None:
        self._run("DELETE FROM reminders WHERE trip_id = ? AND member_id = ?", trip_id, member_id)

    def alerted_empty(self, trip: Trip) -> bool:
        return self._row("SELECT 1 FROM empty_place_alerts WHERE trip_id = ? AND starts_at = ?",
                         trip.id, trip.starts_at) is not None

    def mark_alerted_empty(self, trip: Trip) -> None:
        self._run("INSERT INTO empty_place_alerts VALUES (?,?)", trip.id, trip.starts_at)

    # Mail

    def insert_mail(self, *, key: str, recipient: str, subject: str, body: str, kind: MailKind,
                    reply_to: Optional[str], template_values: Optional[str], member_id: Optional[int],
                    trip_id: Optional[int], expires_at: int, now: int) -> None:
        self._run(
            """INSERT INTO mail (key, recipient, subject, body, kind, reply_to, template_values,
                                 member_id, trip_id, expires_at, next_try)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            key, recipient, subject, body, kind.value, reply_to, template_values,
            member_id, trip_id, expires_at, now,
        )

    def due_mail_ids(self, now: int, limit: int) -> List[int]:
        rows = self._rows("SELECT id FROM mail WHERE state = 'queued' AND next_try <= ? ORDER BY id LIMIT ?",
                          now, limit)
        return [row["id"] for row in rows]

    def mail(self, mail_id: int) -> Optional[QueuedMail]:
        row = self._row("SELECT * FROM mail WHERE id = ?", mail_id)
        return _mail(row) if row else None

    def claim_mail(self, mail_id: int) -> Optional[QueuedMail]:
        """Mark a queued mail as being sent. None if it has gone or been claimed."""
        claimed = self._run("UPDATE mail SET state = 'sending' WHERE id = ? AND state = 'queued'", mail_id)
        return self.mail(mail_id) if claimed.rowcount == 1 else None

    def mail_matching(self, trip_id: Optional[int], member_id: Optional[int],
                      kind: Optional[MailKind], after_id: int = 0) -> List[QueuedMail]:
        """A batch of undelivered mail in id order; None matches anything."""
        rows = self._rows(
            """SELECT * FROM mail WHERE (?1 IS NULL OR trip_id = ?1) AND (?2 IS NULL OR member_id = ?2)
               AND (?3 IS NULL OR kind = ?3) AND id > ?4 ORDER BY id LIMIT ?5""",
            trip_id, member_id, kind.value if kind else None, after_id, limits.MAIL_BATCH,
        )
        return [_mail(row) for row in rows]

    def mark_withdrawn(self, mail_id: int) -> None:
        self._run("UPDATE mail SET withdrawn = 1 WHERE id = ?", mail_id)

    def delete_mail(self, mail_id: int) -> None:
        self._run("DELETE FROM mail WHERE id = ?", mail_id)

    def record_failure(self, mail_id: int, state: MailState, attempts: int,
                       error: Optional[str], next_try: int) -> None:
        self._run("UPDATE mail SET state = ?, attempts = ?, error = ?, next_try = ? WHERE id = ?",
                  state.value, attempts, error, next_try, mail_id)

    def release_interrupted_mail(self) -> None:
        """A mail claimed by a send that never finished goes back in the queue."""
        self._run("DELETE FROM mail WHERE state = 'sending' AND withdrawn")
        self._run("UPDATE mail SET state = 'queued' WHERE state = 'sending'")

    def trim_given_up_mail(self, keep: int) -> None:
        self._run(
            """DELETE FROM mail WHERE id IN (SELECT id FROM mail WHERE state = 'gave_up'
                                             ORDER BY id DESC LIMIT -1 OFFSET ?)""",
            keep,
        )

    def failed_mail(self, limit: int, offset: int) -> List[QueuedMail]:
        rows = self._rows("SELECT * FROM mail WHERE attempts > 0 ORDER BY id LIMIT ? OFFSET ?", limit, offset)
        return [_mail(row) for row in rows]

    # Logging in

    def forget_login_requests(self, up_to: int, keep: int) -> None:
        self._run("DELETE FROM login_requests WHERE at <= ?", up_to)
        self._run(
            """DELETE FROM login_requests WHERE rowid IN
               (SELECT rowid FROM login_requests ORDER BY rowid DESC LIMIT -1 OFFSET ?)""",
            keep,
        )

    def login_request_count(self, email_key: str) -> int:
        return self._count("SELECT COUNT(*) FROM login_requests WHERE email_key = ?", email_key)

    def add_login_request(self, email_key: str, at: int) -> None:
        self._run("INSERT INTO login_requests VALUES (?,?)", email_key, at)

    def add_token(self, digest: str, member_id: int, expires_at: int, now: int) -> None:
        self._run("DELETE FROM login_tokens WHERE expires_at <= ?", now)
        self._run("INSERT INTO login_tokens VALUES (?,?,?)", digest, member_id, expires_at)

    def member_for_token(self, digest: str, now: int) -> Optional[Member]:
        row = self._row(
            """SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id
               WHERE t.hash = ? AND t.expires_at > ? AND m.active""",
            digest, now,
        )
        return _member(row) if row else None

    def add_session(self, digest: str, member_id: int, expires_at: int, now: int, keep: int) -> None:
        self._run("DELETE FROM sessions WHERE expires_at <= ?", now)
        self._run("INSERT INTO sessions VALUES (?,?,?)", digest, member_id, expires_at)
        self._run(
            """DELETE FROM sessions WHERE rowid IN
               (SELECT rowid FROM sessions WHERE member_id = ? ORDER BY rowid DESC LIMIT -1 OFFSET ?)""",
            member_id, keep,
        )

    def member_for_session(self, digest: str, now: int) -> Optional[Member]:
        row = self._row(
            """SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id
               WHERE s.hash = ? AND s.expires_at > ? AND m.active""",
            digest, now,
        )
        return _member(row) if row else None

    def delete_session(self, digest: str) -> None:
        self._run("DELETE FROM sessions WHERE hash = ?", digest)

    def delete_logins(self, member_id: int) -> None:
        """Every session and unused login link of one member."""
        self._run("DELETE FROM sessions WHERE member_id = ?", member_id)
        self._run("DELETE FROM login_tokens WHERE member_id = ?", member_id)

    # History

    def add_history(self, at: int, actor_id: Optional[int], action: str, trip_id: Optional[int],
                    member_id: Optional[int], details: str, keep: int) -> None:
        cursor = self._run(
            "INSERT INTO history (at, actor_id, action, trip_id, member_id, details) VALUES (?,?,?,?,?,?)",
            at, actor_id, action, trip_id, member_id, details,
        )
        self._run("DELETE FROM history WHERE id <= ?", int(cursor.lastrowid or 0) - keep)

    def history(self, trip_id: Optional[int], member_id: Optional[int], before: Optional[int],
                limit: int) -> List[HistoryEntry]:
        """Newest first."""
        rows = self._rows(
            """SELECT h.*, a.name AS actor_name, m.name AS member_name, t.title AS trip_title
               FROM history h
               LEFT JOIN members a ON a.id = h.actor_id
               LEFT JOIN members m ON m.id = h.member_id
               LEFT JOIN trips t ON t.id = h.trip_id
               WHERE (?1 IS NULL OR h.trip_id = ?1) AND (?2 IS NULL OR h.member_id = ?2)
                 AND (?3 IS NULL OR h.id < ?3)
               ORDER BY h.id DESC LIMIT ?4""",
            trip_id, member_id, before, limit,
        )
        return [
            HistoryEntry(row["id"], row["at"], row["actor_id"], row["actor_name"], row["action"],
                         row["trip_id"], row["trip_title"], row["member_id"], row["member_name"],
                         row["details"])
            for row in rows
        ]
