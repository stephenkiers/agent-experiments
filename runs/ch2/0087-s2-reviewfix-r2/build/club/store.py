"""Every database query. Nothing else in the service writes SQL.

Methods run inside the caller's transaction and can raise sqlite3.Error.
Column names built into statements come only from this code.
"""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from collections.abc import Iterable, Sequence

from . import clock
from .models import (
    Action,
    Booking,
    BookingStatus,
    LogEntry,
    MailKind,
    Member,
    Page,
    QueuedMail,
    Trip,
)

Value = str | int | None


def _member(row: sqlite3.Row) -> Member:
    return Member(
        id=int(row["id"]), email=str(row["email"]), email_key=str(row["email_key"]),
        name=str(row["name"]), phone=str(row["phone"]), organiser=bool(row["organiser"]),
        hidden=bool(row["hidden"]), active=bool(row["active"]), verified=bool(row["verified"]))


def _trip(row: sqlite3.Row) -> Trip:
    return Trip(
        id=int(row["id"]), title=str(row["title"]), details=str(row["details"]),
        starts_at=clock.parse(row["starts_at"]), places=int(row["places"]),
        cancelled=bool(row["cancelled"]))


def _booking(row: sqlite3.Row) -> Booking:
    return Booking(
        id=int(row["id"]), trip_id=int(row["trip_id"]), member_id=int(row["member_id"]),
        status=BookingStatus(row["status"]),
        guests=tuple(str(name) for name in json.loads(row["guests"])))


def _mail(row: sqlite3.Row) -> QueuedMail:
    return QueuedMail(
        id=int(row["id"]), uid=str(row["uid"]), kind=MailKind(row["kind"]),
        member_id=row["member_id"], recipient=str(row["recipient"]), trip_id=row["trip_id"],
        values={str(k): str(v) for k, v in json.loads(row["data"]).items()},
        created_at=clock.parse(row["created_at"]), retry_since=clock.parse(row["retry_since"]),
        expires_at=clock.parse(row["expires_at"]) if row["expires_at"] else None,
        attempts=int(row["attempts"]), last_error=row["last_error"],
        abandoned=bool(row["abandoned"]))


def _marks(items: Sequence[object]) -> str:
    return ", ".join("?" * len(items))


# Mail still of interest: neither sent nor dismissed.
_UNSENT = "sent_at IS NULL AND NOT dismissed"


class Store:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def _run(self, sql: str, *args: Value) -> sqlite3.Cursor:
        return self._conn.execute(sql, args)

    def _all(self, sql: str, *args: Value) -> list[sqlite3.Row]:
        return self._run(sql, *args).fetchall()

    def _first(self, sql: str, *args: Value) -> sqlite3.Row | None:
        rows = self._all(sql, *args)
        return rows[0] if rows else None

    def _count(self, sql: str, *args: Value) -> int:
        row = self._first(sql, *args)
        return int(row[0]) if row else 0

    def _insert(self, table: str, values: dict[str, Value]) -> int:
        cursor = self._run(
            f"INSERT INTO {table} ({', '.join(values)}) VALUES ({_marks(list(values))})",
            *values.values())
        assert cursor.lastrowid is not None
        return cursor.lastrowid

    def _set(self, table: str, row_id: int, values: dict[str, Value]) -> None:
        if values:
            assignments = ", ".join(f"{column} = ?" for column in values)
            self._run(f"UPDATE {table} SET {assignments} WHERE id = ?", *values.values(), row_id)

    # ---- odds and ends

    def meta(self, key: str) -> str | None:
        row = self._first("SELECT value FROM meta WHERE key = ?", key)
        return str(row["value"]) if row else None

    def set_meta(self, key: str, value: str) -> None:
        self._run("INSERT OR REPLACE INTO meta VALUES (?, ?)", key, value)

    # ---- members

    def member(self, member_id: int) -> Member | None:
        row = self._first("SELECT * FROM members WHERE id = ?", member_id)
        return _member(row) if row else None

    def member_by_key(self, email_key: str) -> Member | None:
        row = self._first("SELECT * FROM members WHERE email_key = ?", email_key)
        return _member(row) if row else None

    def members(self, page: Page) -> list[Member]:
        return [_member(r) for r in self._all(
            "SELECT * FROM members ORDER BY name, id LIMIT ? OFFSET ?", page.limit, page.offset)]

    def member_count(self) -> int:
        return self._count("SELECT count(*) FROM members")

    def organisers(self) -> list[Member]:
        return [_member(r) for r in self._all(
            "SELECT * FROM members WHERE active AND organiser ORDER BY id")]

    def add_member(self, email: str, email_key: str, name: str, phone: str,
                   organiser: bool) -> int:
        return self._insert("members", {
            "email": email, "email_key": email_key, "name": name, "phone": phone,
            "organiser": organiser})

    def update_member(self, member_id: int, values: dict[str, Value]) -> None:
        self._set("members", member_id, values)

    # ---- trips

    def trip(self, trip_id: int) -> Trip | None:
        row = self._first("SELECT * FROM trips WHERE id = ?", trip_id)
        return _trip(row) if row else None

    def trips(self, page: Page, after: dt.datetime | None) -> list[Trip]:
        """Soonest first; only those starting later than `after`, if given."""
        since = clock.iso(after) if after else ""
        return [_trip(r) for r in self._all(
            "SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id LIMIT ? OFFSET ?",
            since, page.limit, page.offset)]

    def trip_count(self, after: dt.datetime | None) -> int:
        since = clock.iso(after) if after else ""
        return self._count("SELECT count(*) FROM trips WHERE starts_at > ?", since)

    def open_trips(self, now: dt.datetime) -> list[Trip]:
        return [_trip(r) for r in self._all(
            "SELECT * FROM trips WHERE NOT cancelled AND starts_at > ?", clock.iso(now))]

    def add_trip(self, title: str, details: str, starts_at: dt.datetime, places: int) -> int:
        return self._insert("trips", {
            "title": title, "details": details, "starts_at": clock.iso(starts_at),
            "places": places})

    def update_trip(self, trip_id: int, values: dict[str, Value]) -> None:
        self._set("trips", trip_id, values)

    def contact_ids(self, trip_id: int) -> tuple[int, ...]:
        return tuple(int(r["member_id"]) for r in self._all(
            "SELECT member_id FROM trip_contacts WHERE trip_id = ? ORDER BY member_id", trip_id))

    def contacts(self, trip_id: int) -> list[Member]:
        """The trip's contacts who are still organisers."""
        return [_member(r) for r in self._all(
            "SELECT m.* FROM trip_contacts c JOIN members m ON m.id = c.member_id"
            " WHERE c.trip_id = ? AND m.active AND m.organiser ORDER BY m.id", trip_id)]

    def set_contacts(self, trip_id: int, member_ids: Iterable[int]) -> None:
        self._run("DELETE FROM trip_contacts WHERE trip_id = ?", trip_id)
        for member_id in member_ids:
            self._insert("trip_contacts", {"trip_id": trip_id, "member_id": member_id})

    def drop_contact(self, member_id: int) -> None:
        self._run("DELETE FROM trip_contacts WHERE member_id = ?", member_id)

    # ---- bookings

    def booking(self, trip_id: int, member_id: int) -> Booking | None:
        row = self._first(
            "SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)
        return _booking(row) if row else None

    def bookings(self, trip_id: int, status: BookingStatus | None = None) -> list[Booking]:
        """In the order people joined."""
        wanted = status.value if status else None
        return [_booking(r) for r in self._all(
            "SELECT * FROM bookings WHERE trip_id = ? AND (? IS NULL OR status = ?) ORDER BY id",
            trip_id, wanted, wanted)]

    def booked_members(self, trip_id: int) -> list[tuple[Booking, Member]]:
        found = []
        for booking in self.bookings(trip_id):
            member = self.member(booking.member_id)
            if member:
                found.append((booking, member))
        return found

    def future_bookings(self, member_id: int, now: dt.datetime) -> list[tuple[Trip, Booking]]:
        """A member's places on trips still to come, leaving out cancelled ones."""
        rows = self._all(
            "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id"
            " WHERE b.member_id = ? AND NOT t.cancelled AND t.starts_at > ?"
            " ORDER BY t.starts_at, t.id", member_id, clock.iso(now))
        found = []
        for trip in map(_trip, rows):
            booking = self.booking(trip.id, member_id)
            if booking:
                found.append((trip, booking))
        return found

    def add_booking(self, trip_id: int, member_id: int, status: BookingStatus,
                    guests: Sequence[str], queue_number: int | None = None) -> Booking:
        """`queue_number` puts a restored booking back where it was."""
        values: dict[str, Value] = {
            "trip_id": trip_id, "member_id": member_id, "status": status.value,
            "guests": json.dumps(list(guests))}
        if queue_number is not None:
            values["id"] = queue_number
        booking_id = self._insert("bookings", values)
        return Booking(booking_id, trip_id, member_id, status, tuple(guests))

    def update_booking(self, booking_id: int, status: BookingStatus,
                       guests: Sequence[str]) -> None:
        self._set("bookings", booking_id,
                  {"status": status.value, "guests": json.dumps(list(guests))})

    def delete_booking(self, booking_id: int) -> None:
        self._run("DELETE FROM bookings WHERE id = ?", booking_id)

    # ---- logging in

    def add_login_token(self, secret_hash: str, member_id: int, expires: dt.datetime) -> None:
        self._insert("login_tokens", {
            "hash": secret_hash, "member_id": member_id, "expires_at": clock.iso(expires)})

    def add_session(self, secret_hash: str, member_id: int, expires: dt.datetime) -> None:
        self._insert("sessions", {
            "hash": secret_hash, "member_id": member_id, "expires_at": clock.iso(expires)})

    def token_member(self, secret_hash: str, now: dt.datetime) -> Member | None:
        return self._holder("login_tokens", secret_hash, now)

    def session_member(self, secret_hash: str, now: dt.datetime) -> Member | None:
        return self._holder("sessions", secret_hash, now)

    def _holder(self, table: str, secret_hash: str, now: dt.datetime) -> Member | None:
        row = self._first(
            f"SELECT m.* FROM {table} s JOIN members m ON m.id = s.member_id"
            " WHERE s.hash = ? AND s.expires_at > ? AND m.active", secret_hash, clock.iso(now))
        return _member(row) if row else None

    def delete_session(self, secret_hash: str) -> None:
        self._run("DELETE FROM sessions WHERE hash = ?", secret_hash)

    def delete_secrets(self, member_id: int) -> None:
        self._run("DELETE FROM sessions WHERE member_id = ?", member_id)
        self._run("DELETE FROM login_tokens WHERE member_id = ?", member_id)

    def forget_login_requests(self, until: dt.datetime) -> None:
        self._run("DELETE FROM login_requests WHERE at <= ?", clock.iso(until))

    def login_requests(self, email_key: str) -> int:
        return self._count("SELECT count(*) FROM login_requests WHERE email_key = ?", email_key)

    def all_login_requests(self) -> int:
        return self._count("SELECT count(*) FROM login_requests")

    def add_login_request(self, email_key: str, now: dt.datetime) -> None:
        self._insert("login_requests", {"email_key": email_key, "at": clock.iso(now)})

    # ---- reminders

    def reminded(self, trip_id: int, member_id: int) -> bool:
        return self._count("SELECT count(*) FROM reminders WHERE trip_id = ? AND member_id = ?",
                           trip_id, member_id) > 0

    def mark_reminded(self, trip_id: int, member_id: int) -> None:
        self._insert("reminders", {"trip_id": trip_id, "member_id": member_id})

    def forget_reminders(self, trip_id: int, member_id: int | None = None) -> None:
        self._run("DELETE FROM reminders WHERE trip_id = ? AND (? IS NULL OR member_id = ?)",
                  trip_id, member_id, member_id)

    # ---- mail

    def add_mail(self, uid: str, kind: MailKind, member_id: int | None, recipient: str,
                 trip_id: int | None, values: dict[str, str], now: dt.datetime,
                 expires_at: dt.datetime | None) -> None:
        stamp = clock.iso(now)
        self._insert("mail", {
            "uid": uid, "kind": kind.value, "member_id": member_id, "recipient": recipient,
            "trip_id": trip_id, "data": json.dumps(values), "created_at": stamp,
            "retry_since": stamp, "next_attempt_at": stamp,
            "expires_at": clock.iso(expires_at) if expires_at else None})

    def mail(self, mail_id: int) -> QueuedMail | None:
        """An email not yet sent or dismissed."""
        row = self._first(f"SELECT * FROM mail WHERE id = ? AND {_UNSENT}", mail_id)
        return _mail(row) if row else None

    def due_mail_ids(self, now: dt.datetime) -> list[int]:
        return [int(r["id"]) for r in self._all(
            f"SELECT id FROM mail WHERE {_UNSENT} AND NOT abandoned AND next_attempt_at <= ?"
            " ORDER BY id", clock.iso(now))]

    def expired_mail(self, now: dt.datetime) -> list[QueuedMail]:
        return [_mail(r) for r in self._all(
            f"SELECT * FROM mail WHERE {_UNSENT} AND NOT abandoned AND expires_at <= ?",
            clock.iso(now))]

    def unsent_trip_mail(self, trip_id: int) -> list[QueuedMail]:
        return [_mail(r) for r in self._all(
            f"SELECT * FROM mail WHERE {_UNSENT} AND trip_id = ? ORDER BY id", trip_id)]

    def rewrite_mail(self, mail_id: int, values: dict[str, str],
                     expires_at: dt.datetime) -> None:
        self._set("mail", mail_id,
                  {"data": json.dumps(values), "expires_at": clock.iso(expires_at)})

    def mark_sent(self, mail_id: int, recipient: str, now: dt.datetime) -> None:
        self._set("mail", mail_id, {"sent_at": clock.iso(now), "recipient": recipient})

    def mark_failed(self, mail_id: int, recipient: str, attempts: int, error: str,
                    next_attempt: dt.datetime, abandoned: bool) -> None:
        self._set("mail", mail_id, {
            "recipient": recipient, "attempts": attempts, "last_error": error,
            "next_attempt_at": clock.iso(next_attempt), "abandoned": abandoned})

    def revive_mail(self, mail_id: int, now: dt.datetime) -> None:
        """Start trying again from scratch."""
        self._set("mail", mail_id, {
            "abandoned": False, "attempts": 0, "retry_since": clock.iso(now),
            "next_attempt_at": clock.iso(now)})

    def dismiss_mail(self, mail_id: int) -> None:
        self._set("mail", mail_id, {"dismissed": True})

    def unsent_member_mail(self, member_id: int) -> list[QueuedMail]:
        return [_mail(r) for r in self._all(
            f"SELECT * FROM mail WHERE {_UNSENT} AND member_id = ? ORDER BY id", member_id)]

    def delete_member_mail(self, member_id: int) -> None:
        self._run("DELETE FROM mail WHERE member_id = ? AND sent_at IS NULL", member_id)

    def delete_trip_mail(self, trip_id: int, kinds: Sequence[MailKind],
                         member_id: int | None = None) -> None:
        """Withdraw unsent mail about a trip."""
        self._run(
            f"DELETE FROM mail WHERE sent_at IS NULL AND trip_id = ? AND kind IN"
            f" ({_marks(kinds)}) AND (? IS NULL OR member_id = ?)",
            trip_id, *[k.value for k in kinds], member_id, member_id)

    def failures(self, page: Page) -> list[QueuedMail]:
        return [_mail(r) for r in self._all(
            f"SELECT * FROM mail WHERE {_UNSENT} AND last_error IS NOT NULL"
            " ORDER BY id LIMIT ? OFFSET ?", page.limit, page.offset)]

    def failure_count(self) -> int:
        return self._count(
            f"SELECT count(*) FROM mail WHERE {_UNSENT} AND last_error IS NOT NULL")

    # ---- the log

    def add_log(self, at: dt.datetime, actor_id: int | None, action: Action, trip_id: int | None,
                member_id: int | None, detail: dict[str, object]) -> None:
        self._insert("log", {
            "at": clock.iso(at), "actor_id": actor_id, "action": action.value, "trip_id": trip_id,
            "member_id": member_id, "detail": json.dumps(detail)})

    def log_entries(self, limit: int, before: int, trip_id: int | None,
                    member_id: int | None) -> list[LogEntry]:
        """The latest `limit` entries with an id below `before`, oldest first."""
        rows = self._all(
            "SELECT l.*, a.name AS actor_name, m.name AS member_name, t.title AS trip_title"
            " FROM log l LEFT JOIN members a ON a.id = l.actor_id"
            " LEFT JOIN members m ON m.id = l.member_id LEFT JOIN trips t ON t.id = l.trip_id"
            " WHERE l.id < ? AND (? IS NULL OR l.trip_id = ?)"
            " AND (? IS NULL OR l.member_id = ?) ORDER BY l.id DESC LIMIT ?",
            before, trip_id, trip_id, member_id, member_id, limit)
        return [LogEntry(
            id=int(r["id"]), at=clock.parse(r["at"]), actor_id=r["actor_id"],
            actor_name=r["actor_name"], action=Action(r["action"]), trip_id=r["trip_id"],
            trip_title=r["trip_title"], member_id=r["member_id"], member_name=r["member_name"],
            detail=dict(json.loads(r["detail"]))) for r in reversed(rows)]

    # ---- retention

    def prune(self, now: dt.datetime, sent_mail: dt.timedelta, failed_mail: dt.timedelta,
              log_age: dt.timedelta, reminder_age: dt.timedelta) -> None:
        """Delete what is past keeping. Trips, members and bookings are history
        the club wants, so they stay."""
        self._run("DELETE FROM sessions WHERE expires_at <= ?", clock.iso(now))
        self._run("DELETE FROM login_tokens WHERE expires_at <= ?", clock.iso(now))
        self._run("DELETE FROM mail WHERE sent_at <= ?", clock.iso(now - sent_mail))
        self._run("DELETE FROM mail WHERE sent_at IS NULL AND (abandoned OR dismissed)"
                  " AND created_at <= ?", clock.iso(now - failed_mail))
        self._run("DELETE FROM log WHERE at <= ?", clock.iso(now - log_age))
        self._run("DELETE FROM reminders WHERE trip_id IN"
                  " (SELECT id FROM trips WHERE starts_at <= ?)", clock.iso(now - reminder_age))
