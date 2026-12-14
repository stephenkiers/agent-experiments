"""The storage layer: every SQL statement is here, and callers see only typed records.

Repository methods must be called inside Store.transaction(), and may raise sqlite3.Error.
"""
import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime
from typing import Dict, Iterator, List, Optional, Tuple

from .clock import parse_iso, to_iso
from .errors import StartupError
from .models import (Booking, BookingStatus, LogAction, LogEntry, Mail, MailKind, MailState,
                     Member, Seat, Trip)

SCHEMA_VERSION = 2
SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL, email_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL, phone TEXT NOT NULL, organiser INTEGER NOT NULL,
    active INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, starts_at TEXT NOT NULL,
    places INTEGER NOT NULL, cancelled INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT, trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    status TEXT NOT NULL, guests TEXT NOT NULL, accept_from TEXT, UNIQUE (trip_id, member_id));
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS login_requests (email_key TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tokens (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS mails (
    id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, member_id INTEGER,
    trip_id INTEGER, to_addr TEXT NOT NULL, context TEXT NOT NULL, subject TEXT,
    state TEXT NOT NULL, created_at TEXT NOT NULL, next_attempt_at TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0, last_attempt_at TEXT, last_error TEXT);
CREATE INDEX IF NOT EXISTS mails_due ON mails (state, next_attempt_at);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, actor_id INTEGER,
    action TEXT NOT NULL, trip_id INTEGER, member_id INTEGER, detail TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def email_key(email: str) -> str:
    """Addresses are compared ignoring case and spaces."""
    return "".join(email.split()).lower()


def _optional_time(text: Optional[str]) -> Optional[datetime]:
    return None if text is None else parse_iso(text)


def _member(row: sqlite3.Row) -> Member:
    return Member(row["id"], row["email"], row["name"], row["phone"], bool(row["organiser"]),
                  bool(row["active"]))


def _trip(row: sqlite3.Row) -> Trip:
    return Trip(row["id"], row["title"], parse_iso(row["starts_at"]), row["places"],
                bool(row["cancelled"]))


def _booking(row: sqlite3.Row) -> Booking:
    return Booking(row["id"], row["trip_id"], row["member_id"], BookingStatus(row["status"]),
                   tuple(json.loads(row["guests"])), _optional_time(row["accept_from"]))


def _mail(row: sqlite3.Row) -> Mail:
    return Mail(row["id"], MailKind(row["kind"]), row["member_id"], row["trip_id"],
                row["to_addr"], json.loads(row["context"]), MailState(row["state"]),
                row["subject"], parse_iso(row["created_at"]), row["attempts"],
                _optional_time(row["last_attempt_at"]), row["last_error"])


class Repository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._db = connection

    # members
    def member(self, member_id: int) -> Optional[Member]:
        row = self._db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
        return _member(row) if row else None

    def active_member(self, member_id: int) -> Optional[Member]:
        member = self.member(member_id)
        return member if member and member.active else None

    def member_by_email(self, email: str) -> Optional[Member]:
        row = self._db.execute("SELECT * FROM members WHERE email_key = ?",
                               (email_key(email),)).fetchone()
        return _member(row) if row else None

    def members(self, limit: int) -> List[Member]:
        rows = self._db.execute("SELECT * FROM members ORDER BY name COLLATE NOCASE, id LIMIT ?",
                                (limit,))
        return [_member(r) for r in rows]

    def has_members(self) -> bool:
        return self._db.execute("SELECT 1 FROM members LIMIT 1").fetchone() is not None

    def first_organiser(self) -> Optional[Member]:
        row = self._db.execute(
            "SELECT * FROM members WHERE organiser AND active ORDER BY id LIMIT 1").fetchone()
        return _member(row) if row else None

    def has_other_organiser(self, member_id: int) -> bool:
        return self._db.execute("SELECT 1 FROM members WHERE organiser AND active AND id != ?",
                                (member_id,)).fetchone() is not None

    def add_member(self, email: str, name: str, phone: str, organiser: bool) -> int:
        cursor = self._db.execute(
            "INSERT INTO members (email, email_key, name, phone, organiser, active) "
            "VALUES (?, ?, ?, ?, ?, 1)", (email, email_key(email), name, phone, organiser))
        return int(cursor.lastrowid or 0)

    def save_member(self, member: Member) -> None:
        self._db.execute(
            "UPDATE members SET email = ?, email_key = ?, name = ?, phone = ?, organiser = ?, "
            "active = ? WHERE id = ?",
            (member.email, email_key(member.email), member.name, member.phone, member.organiser,
             member.active, member.id))

    # trips and contacts
    def trip(self, trip_id: int) -> Optional[Trip]:
        row = self._db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
        return _trip(row) if row else None

    def upcoming_trips(self, now: datetime, limit: int) -> List[Trip]:
        rows = self._db.execute(
            "SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id LIMIT ?",
            (to_iso(now), limit))
        return [_trip(r) for r in rows]

    def latest_trips(self, limit: int) -> List[Trip]:
        """The newest `limit` trips by start time, soonest first."""
        rows = self._db.execute("SELECT * FROM trips ORDER BY starts_at DESC, id DESC LIMIT ?",
                                (limit,)).fetchall()
        return [_trip(r) for r in reversed(rows)]

    def add_trip(self, title: str, starts_at: datetime, places: int) -> int:
        cursor = self._db.execute(
            "INSERT INTO trips (title, starts_at, places, cancelled) VALUES (?, ?, ?, 0)",
            (title, to_iso(starts_at), places))
        return int(cursor.lastrowid or 0)

    def save_trip(self, trip: Trip) -> None:
        self._db.execute(
            "UPDATE trips SET title = ?, starts_at = ?, places = ?, cancelled = ? WHERE id = ?",
            (trip.title, to_iso(trip.starts_at), trip.places, trip.cancelled, trip.id))

    def contacts(self, trip_id: int) -> List[Member]:
        rows = self._db.execute(
            "SELECT m.* FROM contacts c JOIN members m ON m.id = c.member_id "
            "WHERE c.trip_id = ? AND m.active AND m.organiser ORDER BY m.id", (trip_id,))
        return [_member(r) for r in rows]

    def set_contacts(self, trip_id: int, member_ids: Tuple[int, ...]) -> None:
        self._db.execute("DELETE FROM contacts WHERE trip_id = ?", (trip_id,))
        self._db.executemany("INSERT INTO contacts VALUES (?, ?)",
                             [(trip_id, i) for i in member_ids])

    def remove_as_contact(self, member_id: int) -> None:
        self._db.execute("DELETE FROM contacts WHERE member_id = ?", (member_id,))

    # bookings
    def booking(self, trip_id: int, member_id: int) -> Optional[Booking]:
        row = self._db.execute("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                               (trip_id, member_id)).fetchone()
        return _booking(row) if row else None

    def seats(self, trip_id: int, status: BookingStatus) -> List[Seat]:
        """Bookings with their members, in queue order."""
        rows = self._db.execute(
            "SELECT * FROM bookings WHERE trip_id = ? AND status = ? ORDER BY id",
            (trip_id, status.value)).fetchall()
        seats = []
        for row in rows:
            member = self.member(row["member_id"])
            if member:
                seats.append(Seat(_booking(row), member))
        return seats

    def held_bookings(self, now: datetime) -> List[Booking]:
        """Waiting bookings on upcoming trips that are still marked as held back."""
        rows = self._db.execute(
            "SELECT b.* FROM bookings b JOIN trips t ON t.id = b.trip_id "
            "WHERE b.accept_from IS NOT NULL AND b.status = ? AND t.starts_at > ? "
            "AND NOT t.cancelled ORDER BY b.id", (BookingStatus.WAITING.value, to_iso(now)))
        return [_booking(r) for r in rows]

    def upcoming_trip_ids_of(self, member_id: int, now: datetime) -> List[int]:
        rows = self._db.execute(
            "SELECT b.trip_id FROM bookings b JOIN trips t ON t.id = b.trip_id "
            "WHERE b.member_id = ? AND t.starts_at > ?", (member_id, to_iso(now)))
        return [r["trip_id"] for r in rows]

    def add_booking(self, trip_id: int, member_id: int, status: BookingStatus,
                    guests: Tuple[str, ...], accept_from: Optional[datetime]) -> None:
        self._db.execute(
            "INSERT INTO bookings (trip_id, member_id, status, guests, accept_from) "
            "VALUES (?, ?, ?, ?, ?)",
            (trip_id, member_id, status.value, json.dumps(guests),
             None if accept_from is None else to_iso(accept_from)))

    def save_booking(self, booking: Booking) -> None:
        self._db.execute(
            "UPDATE bookings SET status = ?, guests = ?, accept_from = ? WHERE id = ?",
            (booking.status.value, json.dumps(booking.guests),
             None if booking.accept_from is None else to_iso(booking.accept_from), booking.id))

    def delete_booking(self, booking_id: int) -> None:
        self._db.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))

    # reminders
    def claim_reminder(self, trip_id: int, member_id: int) -> bool:
        """True if no reminder was recorded yet; records it."""
        return self._db.execute("INSERT OR IGNORE INTO reminders VALUES (?, ?)",
                                (trip_id, member_id)).rowcount == 1

    def clear_reminders(self, trip_id: int) -> None:
        self._db.execute("DELETE FROM reminders WHERE trip_id = ?", (trip_id,))

    def clear_reminder(self, trip_id: int, member_id: int) -> None:
        self._db.execute("DELETE FROM reminders WHERE trip_id = ? AND member_id = ?",
                         (trip_id, member_id))

    # login links and sessions (only hashes are stored)
    def record_login_request(self, address: str, at: datetime) -> None:
        self._db.execute("INSERT INTO login_requests VALUES (?, ?)",
                         (email_key(address), to_iso(at)))

    def count_login_requests(self, address: str, since: datetime) -> int:
        row = self._db.execute(
            "SELECT COUNT(*) FROM login_requests WHERE email_key = ? AND at > ?",
            (email_key(address), to_iso(since))).fetchone()
        return int(row[0])

    def add_token(self, digest: str, member_id: int, expires: datetime) -> None:
        self._db.execute("INSERT INTO tokens VALUES (?, ?, ?)",
                         (digest, member_id, to_iso(expires)))

    def delete_token(self, digest: str) -> None:
        self._db.execute("DELETE FROM tokens WHERE hash = ?", (digest,))

    def member_for_token(self, digest: str, now: datetime) -> Optional[Member]:
        row = self._db.execute(
            "SELECT m.* FROM tokens t JOIN members m ON m.id = t.member_id "
            "WHERE t.hash = ? AND t.expires > ? AND m.active", (digest, to_iso(now))).fetchone()
        return _member(row) if row else None

    def add_session(self, digest: str, member_id: int, expires: datetime) -> None:
        self._db.execute("INSERT INTO sessions VALUES (?, ?, ?)",
                         (digest, member_id, to_iso(expires)))

    def member_for_session(self, digest: str, now: datetime) -> Optional[Member]:
        row = self._db.execute(
            "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
            "WHERE s.hash = ? AND s.expires > ? AND m.active", (digest, to_iso(now))).fetchone()
        return _member(row) if row else None

    def delete_session(self, digest: str) -> None:
        self._db.execute("DELETE FROM sessions WHERE hash = ?", (digest,))

    def delete_sessions_of(self, member_id: int) -> None:
        self._db.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))

    def delete_tokens_of(self, member_id: int) -> None:
        self._db.execute("DELETE FROM tokens WHERE member_id = ?", (member_id,))

    # mail queue
    def add_mail(self, kind: MailKind, member_id: Optional[int], trip_id: Optional[int],
                 to_addr: str, context: Dict[str, str], now: datetime) -> None:
        self._db.execute(
            "INSERT INTO mails (kind, member_id, trip_id, to_addr, context, state, created_at, "
            "next_attempt_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (kind.value, member_id, trip_id, to_addr, json.dumps(context),
             MailState.PENDING.value, to_iso(now), to_iso(now)))

    def mail(self, mail_id: int) -> Optional[Mail]:
        row = self._db.execute("SELECT * FROM mails WHERE id = ?", (mail_id,)).fetchone()
        return _mail(row) if row else None

    def due_mail_ids(self, now: datetime, limit: int) -> List[int]:
        rows = self._db.execute(
            "SELECT id FROM mails WHERE state = ? AND next_attempt_at <= ? ORDER BY id LIMIT ?",
            (MailState.PENDING.value, to_iso(now), limit))
        return [r["id"] for r in rows]

    def pending_mail(self, kind: MailKind, trip_id: int) -> List[Mail]:
        rows = self._db.execute(
            "SELECT * FROM mails WHERE state = ? AND kind = ? AND trip_id = ?",
            (MailState.PENDING.value, kind.value, trip_id))
        return [_mail(r) for r in rows]

    def close_mail(self, mail_id: int, state: MailState, subject: Optional[str] = None,
                   error: Optional[str] = None, attempted_at: Optional[datetime] = None) -> None:
        """Move mail to a final state. Its context is cleared, whatever the state."""
        self._db.execute(
            "UPDATE mails SET state = ?, context = '{}', subject = COALESCE(?, subject), "
            "last_error = ?, last_attempt_at = COALESCE(?, last_attempt_at) WHERE id = ?",
            (state.value, subject, error,
             None if attempted_at is None else to_iso(attempted_at), mail_id))

    def retry_mail(self, mail_id: int, subject: Optional[str], error: str,
                   attempted_at: datetime, next_attempt_at: datetime) -> None:
        self._db.execute(
            "UPDATE mails SET attempts = attempts + 1, subject = ?, last_error = ?, "
            "last_attempt_at = ?, next_attempt_at = ? WHERE id = ?",
            (subject, error, to_iso(attempted_at), to_iso(next_attempt_at), mail_id))

    def hurry_mail_to(self, member_id: int, now: datetime) -> None:
        self._db.execute(
            "UPDATE mails SET next_attempt_at = ? WHERE member_id = ? AND state = ?",
            (to_iso(now), member_id, MailState.PENDING.value))

    def drop_mail_to(self, member_id: int, kind: Optional[MailKind] = None) -> None:
        """Withdraw a member's unsent mail, of one kind or all."""
        wanted = None if kind is None else kind.value
        self._db.execute(
            "UPDATE mails SET state = ?, context = '{}' WHERE member_id = ? AND state = ? "
            "AND kind = COALESCE(?, kind)",
            (MailState.DROPPED.value, member_id, MailState.PENDING.value, wanted))

    def failed_mail(self, limit: int) -> List[Mail]:
        """Newest first: mail that has failed and not gone, or never will."""
        rows = self._db.execute(
            "SELECT * FROM mails WHERE state = ? OR (state = ? AND last_error IS NOT NULL) "
            "ORDER BY id DESC LIMIT ?",
            (MailState.UNDELIVERED.value, MailState.PENDING.value, limit))
        return [_mail(r) for r in rows]

    # history
    def add_log(self, at: datetime, actor_id: Optional[int], action: LogAction,
                trip_id: Optional[int], member_id: Optional[int],
                detail: Dict[str, object]) -> None:
        self._db.execute(
            "INSERT INTO log (at, actor_id, action, trip_id, member_id, detail) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (to_iso(at), actor_id, action.value, trip_id, member_id, json.dumps(detail)))

    def log_entries(self, trip_id: Optional[int], member_id: Optional[int],
                    before: Optional[int], limit: int) -> List[LogEntry]:
        """The latest `limit` matching entries (older than `before`), oldest first."""
        rows = self._db.execute(
            "SELECT l.*, a.name AS actor_name, m.name AS member_name, t.title AS trip_title "
            "FROM log l LEFT JOIN members a ON a.id = l.actor_id "
            "LEFT JOIN members m ON m.id = l.member_id LEFT JOIN trips t ON t.id = l.trip_id "
            "WHERE (?1 IS NULL OR l.trip_id = ?1) AND (?2 IS NULL OR l.member_id = ?2) "
            "AND (?3 IS NULL OR l.id < ?3) ORDER BY l.id DESC LIMIT ?4",
            (trip_id, member_id, before, limit)).fetchall()
        return [LogEntry(r["id"], parse_iso(r["at"]), LogAction(r["action"]), r["actor_id"],
                         r["actor_name"], r["member_id"], r["member_name"], r["trip_id"],
                         r["trip_title"], json.loads(r["detail"])) for r in reversed(rows)]

    # odds and ends
    def flag(self, key: str) -> bool:
        return self._db.execute("SELECT 1 FROM meta WHERE key = ?", (key,)).fetchone() is not None

    def set_flag(self, key: str) -> None:
        self._db.execute("INSERT OR IGNORE INTO meta VALUES (?, '1')", (key,))

    def prune(self, now: datetime, login_requests_before: datetime,
              mail_before: datetime, log_before: datetime) -> None:
        self._db.execute("DELETE FROM tokens WHERE expires <= ?", (to_iso(now),))
        self._db.execute("DELETE FROM sessions WHERE expires <= ?", (to_iso(now),))
        self._db.execute("DELETE FROM login_requests WHERE at <= ?",
                         (to_iso(login_requests_before),))
        self._db.execute("DELETE FROM mails WHERE state != ? AND created_at < ?",
                         (MailState.PENDING.value, to_iso(mail_before)))
        self._db.execute("DELETE FROM log WHERE at < ?", (to_iso(log_before),))


class Store:
    """One SQLite connection, used by one transaction at a time."""

    def __init__(self, data_dir: str) -> None:
        """Open or create the database. Raises StartupError or sqlite3.Error."""
        self._lock = threading.RLock()
        self._db = sqlite3.connect(os.path.join(data_dir, "club.db"),
                                   check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        version = self._db.execute("PRAGMA user_version").fetchone()[0]
        empty = self._db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone() is None
        if not empty and version != SCHEMA_VERSION:
            self._db.close()
            raise StartupError("club.db was made by another version of this service. "
                               "Start with an empty DATA_DIR.")
        self._db.executescript(SCHEMA)
        self._db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    @contextmanager
    def transaction(self) -> Iterator[Repository]:
        """Commit on leaving the block, roll back if it raises (the error propagates)."""
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                yield Repository(self._db)
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise

    def close(self) -> None:
        with self._lock:
            self._db.close()
