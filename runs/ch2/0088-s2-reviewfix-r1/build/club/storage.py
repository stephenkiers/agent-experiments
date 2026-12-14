"""SQLite storage: the only module that contains SQL or sees database rows.

Every method may raise sqlite3.Error. All access goes through Store.transaction(),
one at a time.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from .models import Action, Booking, LogEntry, Mail, MailKind, Member, Status, Trip

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    email_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    phone TEXT NOT NULL,
    organiser INTEGER NOT NULL,
    active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS login_tokens (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS link_requests (email_key TEXT NOT NULL, at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at INTEGER NOT NULL,
    places INTEGER NOT NULL,
    cancelled INTEGER NOT NULL DEFAULT 0,
    schedule INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
    guests TEXT NOT NULL,
    UNIQUE (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL, schedule INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id, schedule)
);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at INTEGER NOT NULL,
    actor_id INTEGER,
    action TEXT NOT NULL,
    trip_id INTEGER,
    member_id INTEGER,
    detail TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS outgoing (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT NOT NULL,
    kind TEXT NOT NULL,
    recipient TEXT NOT NULL,
    field_values TEXT NOT NULL,      -- emptied once sent
    subject TEXT,
    trip_id INTEGER,
    member_id INTEGER,
    request_id TEXT NOT NULL,
    created_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,     -- stop trying after this (club clock)
    sent_at INTEGER,
    abandoned INTEGER NOT NULL DEFAULT 0,
    attempts INTEGER NOT NULL DEFAULT 0,
    next_try REAL NOT NULL DEFAULT 0,  -- system time, for backing off
    last_error TEXT
);
"""


def _member(row: sqlite3.Row) -> Member:
    return Member(row["id"], row["email"], row["email_key"], row["name"], row["phone"],
                  bool(row["organiser"]), bool(row["active"]))


def _trip(row: sqlite3.Row) -> Trip:
    return Trip(row["id"], row["title"], row["starts_at"], row["places"],
                bool(row["cancelled"]), row["schedule"])


def _booking(row: sqlite3.Row) -> Booking:
    return Booking(row["id"], row["trip_id"], row["member_id"], Status(row["status"]),
                   tuple(json.loads(row["guests"])))


def _mail(row: sqlite3.Row) -> Mail:
    return Mail(row["id"], row["key"], MailKind(row["kind"]), row["recipient"],
                json.loads(row["field_values"]), row["subject"], row["trip_id"],
                row["member_id"], row["request_id"], row["created_at"], row["expires_at"],
                row["attempts"], row["sent_at"] is not None, bool(row["abandoned"]),
                row["last_error"])


class Db:
    """Typed reads and writes, inside one transaction."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    def _run(self, sql: str, *args: object) -> sqlite3.Cursor:
        return self._connection.execute(sql, args)

    def _row(self, sql: str, *args: object) -> sqlite3.Row | None:
        row: sqlite3.Row | None = self._run(sql, *args).fetchone()
        return row

    def _rows(self, sql: str, *args: object) -> list[sqlite3.Row]:
        return self._run(sql, *args).fetchall()

    def _insert(self, sql: str, *args: object) -> int:
        row_id = self._run(sql, *args).lastrowid
        if row_id is None:
            raise sqlite3.DatabaseError("the insert returned no id")
        return row_id

    # --- members ------------------------------------------------------------------

    def member(self, member_id: int) -> Member | None:
        """Any member, including removed ones."""
        row = self._row("SELECT * FROM members WHERE id = ?", member_id)
        return _member(row) if row else None

    def member_by_key(self, email_key: str) -> Member | None:
        row = self._row("SELECT * FROM members WHERE email_key = ?", email_key)
        return _member(row) if row else None

    def members(self, include_removed: bool) -> list[Member]:
        return [_member(row) for row in self._rows(
            "SELECT * FROM members WHERE active = 1 OR ? ORDER BY name, id", include_removed)]

    def organisers(self) -> list[Member]:
        return [_member(row) for row in self._rows(
            "SELECT * FROM members WHERE active = 1 AND organiser = 1 ORDER BY id")]

    def insert_member(self, email: str, email_key: str, name: str, phone: str,
                      organiser: bool) -> int:
        return self._insert(
            "INSERT INTO members (email, email_key, name, phone, organiser) "
            "VALUES (?, ?, ?, ?, ?)", email, email_key, name, phone, organiser)

    def set_member_name(self, member_id: int, name: str) -> None:
        self._run("UPDATE members SET name = ? WHERE id = ?", name, member_id)

    def set_member_phone(self, member_id: int, phone: str) -> None:
        self._run("UPDATE members SET phone = ? WHERE id = ?", phone, member_id)

    def set_member_email(self, member_id: int, email: str, email_key: str) -> None:
        self._run("UPDATE members SET email = ?, email_key = ? WHERE id = ?",
                  email, email_key, member_id)

    def set_member_organiser(self, member_id: int, organiser: bool) -> None:
        self._run("UPDATE members SET organiser = ? WHERE id = ?", organiser, member_id)

    def set_member_active(self, member_id: int, active: bool) -> None:
        self._run("UPDATE members SET active = ? WHERE id = ?", active, member_id)

    # --- logging in -----------------------------------------------------------------

    def count_link_requests(self, email_key: str, since: int) -> int:
        row = self._row("SELECT count(*) AS n FROM link_requests WHERE email_key = ? AND at > ?",
                        email_key, since)
        return int(row["n"]) if row else 0

    def add_link_request(self, email_key: str, at: int) -> None:
        self._run("INSERT INTO link_requests VALUES (?, ?)", email_key, at)

    def add_login_token(self, token_hash: str, member_id: int, expires_at: int) -> None:
        self._run("INSERT INTO login_tokens VALUES (?, ?, ?)", token_hash, member_id, expires_at)

    def member_for_login_token(self, token_hash: str, now: int) -> Member | None:
        row = self._row(
            "SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id "
            "WHERE t.hash = ? AND t.expires_at > ? AND m.active = 1", token_hash, now)
        return _member(row) if row else None

    def add_session(self, token_hash: str, member_id: int, expires_at: int) -> None:
        self._run("INSERT INTO sessions VALUES (?, ?, ?)", token_hash, member_id, expires_at)

    def member_for_session(self, token_hash: str, now: int) -> Member | None:
        row = self._row(
            "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
            "WHERE s.hash = ? AND s.expires_at > ? AND m.active = 1", token_hash, now)
        return _member(row) if row else None

    def delete_session(self, token_hash: str) -> None:
        self._run("DELETE FROM sessions WHERE hash = ?", token_hash)

    def delete_sessions(self, member_id: int) -> None:
        self._run("DELETE FROM sessions WHERE member_id = ?", member_id)

    def delete_login_tokens(self, member_id: int) -> None:
        self._run("DELETE FROM login_tokens WHERE member_id = ?", member_id)

    def purge_logins(self, now: int, link_requests_before: int) -> None:
        self._run("DELETE FROM sessions WHERE expires_at <= ?", now)
        self._run("DELETE FROM login_tokens WHERE expires_at <= ?", now)
        self._run("DELETE FROM link_requests WHERE at <= ?", link_requests_before)

    # --- trips ----------------------------------------------------------------------

    def trip(self, trip_id: int) -> Trip | None:
        row = self._row("SELECT * FROM trips WHERE id = ?", trip_id)
        return _trip(row) if row else None

    def trips(self, now: int, include_past: bool) -> list[Trip]:
        return [_trip(row) for row in self._rows(
            "SELECT * FROM trips WHERE starts_at > ? OR ? ORDER BY starts_at, id",
            now, include_past)]

    def open_trips(self, now: int) -> list[Trip]:
        """Not started and not cancelled."""
        return [_trip(row) for row in self._rows(
            "SELECT * FROM trips WHERE starts_at > ? AND cancelled = 0 ORDER BY starts_at, id",
            now)]

    def booked_trips_after(self, member_id: int, now: int) -> list[Trip]:
        return [_trip(row) for row in self._rows(
            "SELECT t.* FROM bookings b JOIN trips t ON t.id = b.trip_id "
            "WHERE b.member_id = ? AND t.starts_at > ? ORDER BY t.id", member_id, now)]

    def insert_trip(self, title: str, starts_at: int, places: int) -> int:
        return self._insert("INSERT INTO trips (title, starts_at, places) VALUES (?, ?, ?)",
                            title, starts_at, places)

    def set_trip_title(self, trip_id: int, title: str) -> None:
        self._run("UPDATE trips SET title = ? WHERE id = ?", title, trip_id)

    def set_trip_start(self, trip_id: int, starts_at: int) -> None:
        self._run("UPDATE trips SET starts_at = ?, schedule = schedule + 1 WHERE id = ?",
                  starts_at, trip_id)

    def set_trip_places(self, trip_id: int, places: int) -> None:
        self._run("UPDATE trips SET places = ? WHERE id = ?", places, trip_id)

    def set_trip_cancelled(self, trip_id: int, cancelled: bool) -> None:
        self._run("UPDATE trips SET cancelled = ? WHERE id = ?", cancelled, trip_id)

    def contacts(self, trip_id: int) -> list[Member]:
        return [_member(row) for row in self._rows(
            "SELECT m.* FROM contacts c JOIN members m ON m.id = c.member_id "
            "WHERE c.trip_id = ? ORDER BY m.id", trip_id)]

    def set_contacts(self, trip_id: int, member_ids: list[int]) -> None:
        self._run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
        for member_id in member_ids:
            self._run("INSERT INTO contacts VALUES (?, ?)", trip_id, member_id)

    def delete_contact_everywhere(self, member_id: int) -> None:
        self._run("DELETE FROM contacts WHERE member_id = ?", member_id)

    # --- bookings and reminders -----------------------------------------------------

    def booking(self, trip_id: int, member_id: int) -> Booking | None:
        row = self._row("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                        trip_id, member_id)
        return _booking(row) if row else None

    def bookings(self, trip_id: int, status: Status) -> list[Booking]:
        """In queue order."""
        return [_booking(row) for row in self._rows(
            "SELECT * FROM bookings WHERE trip_id = ? AND status = ? ORDER BY id",
            trip_id, status.value)]

    def insert_booking(self, trip_id: int, member_id: int, status: Status,
                       guests: tuple[str, ...]) -> None:
        self._insert(
            "INSERT INTO bookings (trip_id, member_id, status, guests) VALUES (?, ?, ?, ?)",
            trip_id, member_id, status.value, json.dumps(guests))

    def delete_booking(self, booking_id: int) -> None:
        self._run("DELETE FROM bookings WHERE id = ?", booking_id)

    def set_booking_status(self, booking_id: int, status: Status) -> None:
        self._run("UPDATE bookings SET status = ? WHERE id = ?", status.value, booking_id)

    def set_booking_guests(self, booking_id: int, guests: tuple[str, ...]) -> None:
        self._run("UPDATE bookings SET guests = ? WHERE id = ?", json.dumps(guests), booking_id)

    def has_reminder(self, trip_id: int, member_id: int, schedule: int) -> bool:
        return self._row(
            "SELECT 1 FROM reminders WHERE trip_id = ? AND member_id = ? AND schedule = ?",
            trip_id, member_id, schedule) is not None

    def add_reminder(self, trip_id: int, member_id: int, schedule: int) -> None:
        self._run("INSERT INTO reminders VALUES (?, ?, ?)", trip_id, member_id, schedule)

    def forget_reminder(self, trip_id: int, member_id: int, schedule: int) -> None:
        self._run("DELETE FROM reminders WHERE trip_id = ? AND member_id = ? AND schedule = ?",
                  trip_id, member_id, schedule)

    # --- the log ----------------------------------------------------------------------

    def add_log(self, at: int, actor_id: int | None, action: Action, trip_id: int | None,
                member_id: int | None, detail: dict[str, Any]) -> None:
        self._run(
            "INSERT INTO log (at, actor_id, action, trip_id, member_id, detail) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            at, actor_id, action.value, trip_id, member_id, json.dumps(detail))

    def log_entries(self, trip_id: int | None, member_id: int | None) -> list[LogEntry]:
        rows = self._rows(
            "SELECT l.*, a.name AS actor_name, m.name AS member_name, t.title AS trip_title "
            "FROM log l LEFT JOIN members a ON a.id = l.actor_id "
            "LEFT JOIN members m ON m.id = l.member_id "
            "LEFT JOIN trips t ON t.id = l.trip_id "
            "WHERE (?1 IS NULL OR l.trip_id = ?1) AND (?2 IS NULL OR l.member_id = ?2) "
            "ORDER BY l.id", trip_id, member_id)
        return [LogEntry(row["id"], row["at"], row["actor_id"], row["actor_name"],
                         Action(row["action"]), row["trip_id"], row["trip_title"],
                         row["member_id"], row["member_name"], json.loads(row["detail"]))
                for row in rows]

    # --- the mail queue ---------------------------------------------------------------

    def queue_mail(self, kind: MailKind, recipient: str, values: dict[str, str],
                   trip_id: int | None, member_id: int | None, request_id: str,
                   created_at: int, expires_at: int) -> None:
        self._insert(
            "INSERT INTO outgoing (key, kind, recipient, field_values, trip_id, member_id, "
            "request_id, created_at, expires_at) "
            "VALUES (lower(hex(randomblob(6))), ?, ?, ?, ?, ?, ?, ?, ?)",
            kind.value, recipient, json.dumps(values), trip_id, member_id, request_id,
            created_at, expires_at)

    def mail(self, mail_id: int) -> Mail | None:
        row = self._row("SELECT * FROM outgoing WHERE id = ?", mail_id)
        return _mail(row) if row else None

    def due_mail(self, system_time: float, after_id: int, limit: int) -> list[Mail]:
        return [_mail(row) for row in self._rows(
            "SELECT * FROM outgoing WHERE sent_at IS NULL AND abandoned = 0 "
            "AND next_try <= ? AND id > ? ORDER BY id LIMIT ?", system_time, after_id, limit)]

    def unsent_trip_mail(self, trip_id: int) -> list[Mail]:
        """Including mail given up on, which could still be resent."""
        return [_mail(row) for row in self._rows(
            "SELECT * FROM outgoing WHERE trip_id = ? AND sent_at IS NULL ORDER BY id", trip_id)]

    def failed_mail(self) -> list[Mail]:
        return [_mail(row) for row in self._rows(
            "SELECT * FROM outgoing WHERE sent_at IS NULL AND (attempts > 0 OR abandoned = 1) "
            "ORDER BY id")]

    def abandon_overdue_mail(self, now: int, attempts_max: int) -> None:
        self._run(
            "UPDATE outgoing SET abandoned = 1, "
            "last_error = coalesce(last_error, 'not sent in time') "
            "WHERE sent_at IS NULL AND abandoned = 0 AND (expires_at <= ? OR attempts >= ?)",
            now, attempts_max)
        # A login link that will never be sent must not be kept.
        self._run("UPDATE outgoing SET field_values = '{}' WHERE abandoned = 1 AND kind = ?",
                  MailKind.LOGIN.value)

    def mark_mail_sent(self, mail_id: int, now: int, subject: str | None) -> None:
        self._run(
            "UPDATE outgoing SET sent_at = ?, subject = ?, attempts = attempts + 1, "
            "field_values = '{}' WHERE id = ?", now, subject, mail_id)

    def mark_mail_failed(self, mail_id: int, subject: str | None, error: str,
                         next_try: float) -> None:
        self._run(
            "UPDATE outgoing SET attempts = attempts + 1, subject = ?, last_error = ?, "
            "next_try = ? WHERE id = ?", subject, error, next_try, mail_id)

    def requeue_mail(self, mail_id: int, expires_at: int) -> None:
        self._run(
            "UPDATE outgoing SET abandoned = 0, attempts = 0, next_try = 0, expires_at = ? "
            "WHERE id = ?", expires_at, mail_id)

    def rewrite_mail(self, mail_id: int, values: dict[str, str], expires_at: int) -> None:
        self._run("UPDATE outgoing SET field_values = ?, expires_at = ? WHERE id = ?",
                  json.dumps(values), expires_at, mail_id)

    def redirect_mail(self, member_id: int, recipient: str) -> None:
        self._run(
            "UPDATE outgoing SET recipient = ?, next_try = 0 "
            "WHERE member_id = ? AND sent_at IS NULL", recipient, member_id)

    def delete_mail(self, mail_id: int) -> None:
        self._run("DELETE FROM outgoing WHERE id = ?", mail_id)

    def delete_unsent_mail_to(self, member_id: int) -> None:
        self._run("DELETE FROM outgoing WHERE member_id = ? AND sent_at IS NULL", member_id)

    def delete_unsent_logins(self, member_id: int) -> None:
        self._run("DELETE FROM outgoing WHERE member_id = ? AND sent_at IS NULL AND kind = ?",
                  member_id, MailKind.LOGIN.value)

    def purge_mail(self, before: int) -> None:
        self._run(
            "DELETE FROM outgoing WHERE sent_at <= ? OR (abandoned = 1 AND expires_at <= ?)",
            before, before)


class Store:
    def __init__(self, path: Path) -> None:
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA secure_delete = ON")  # wipe cleared login links
        self._connection.executescript(SCHEMA)

    @contextmanager
    def transaction(self) -> Iterator[Db]:
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield Db(self._connection)
                self._connection.execute("COMMIT")
            except BaseException:
                self._connection.execute("ROLLBACK")
                raise
