"""Every query the service makes. Callers deal in the types from models.py.

All methods raise sqlite3.Error if the database fails. They do not commit: that is
App.unit()'s job.
"""

from __future__ import annotations

import json
import sqlite3

from .models import (
    Action,
    Booking,
    BookingStatus,
    LogEntry,
    MailKind,
    MailState,
    Member,
    QueuedMail,
    Trip,
)

MEMBER_COLUMNS = "m.id, m.email, m.name, m.phone, m.organiser, m.active"


def _member(row: sqlite3.Row) -> Member:
    return Member(row["id"], row["email"], row["name"], row["phone"],
                  bool(row["organiser"]), bool(row["active"]))


def _trip(row: sqlite3.Row) -> Trip:
    return Trip(row["id"], row["title"], row["description"], row["starts_at"],
                row["places"], bool(row["cancelled"]))


def _booking(row: sqlite3.Row) -> Booking:
    return Booking(row["trip_id"], _member(row), BookingStatus(row["status"]),
                   tuple(json.loads(row["guests"])), row["seq"])


def _mail(row: sqlite3.Row) -> QueuedMail:
    return QueuedMail(
        row["id"], row["recipient"], MailKind(row["kind"]), row["subject"],
        json.loads(row["context"]), json.loads(row["reply_to"]), row["created_at"],
        row["expires_at"], row["attempts"], row["error"], MailState(row["state"]),
        row["request_id"])


class Store:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def _one(self, sql: str, *args: object) -> sqlite3.Row | None:
        row: sqlite3.Row | None = self._conn.execute(sql, args).fetchone()
        return row

    def _all(self, sql: str, *args: object) -> list[sqlite3.Row]:
        return self._conn.execute(sql, args).fetchall()

    def _run(self, sql: str, *args: object) -> sqlite3.Cursor:
        return self._conn.execute(sql, args)

    def _insert(self, sql: str, *args: object) -> int:
        row_id = self._run(sql, *args).lastrowid
        assert row_id is not None  # always set after an INSERT
        return row_id

    # --- members -----------------------------------------------------------

    def member(self, member_id: int) -> Member | None:
        """Current or removed; None if the id is unknown."""
        row = self._one(f"SELECT {MEMBER_COLUMNS} FROM members m WHERE m.id = ?", member_id)
        return _member(row) if row else None

    def member_by_email(self, email_key: str) -> Member | None:
        """Current or removed, by validate.email_key; None if unknown."""
        row = self._one(f"SELECT {MEMBER_COLUMNS} FROM members m WHERE m.email_key = ?",
                        email_key)
        return _member(row) if row else None

    def members_page(self, limit: int, offset: int) -> list[Member]:
        """Everyone, by name."""
        return [_member(row) for row in self._all(
            f"SELECT {MEMBER_COLUMNS} FROM members m"
            " ORDER BY m.name COLLATE NOCASE, m.id LIMIT ? OFFSET ?", limit, offset)]

    def insert_member(self, email: str, email_key: str, name: str, phone: str,
                      organiser: bool) -> int:
        """Returns the new id. Raises sqlite3.IntegrityError if the address is taken."""
        return self._insert(
            "INSERT INTO members (email, email_key, name, phone, organiser)"
            " VALUES (?, ?, ?, ?, ?)", email, email_key, name, phone, int(organiser))

    def save_member(self, member: Member, email_key: str) -> None:
        """Write every field. Raises sqlite3.IntegrityError if the address is taken."""
        self._run(
            "UPDATE members SET email = ?, email_key = ?, name = ?, phone = ?, organiser = ?,"
            " active = ? WHERE id = ?", member.email, email_key, member.name, member.phone,
            int(member.organiser), int(member.active), member.id)

    def has_active_organiser(self, other_than: int = 0) -> bool:
        """Whether there is an organiser besides `other_than`."""
        return self._one("SELECT 1 FROM members WHERE active AND organiser AND id != ?",
                         other_than) is not None

    # --- trips and contacts ------------------------------------------------

    def trip(self, trip_id: int) -> Trip | None:
        """None if the id is unknown."""
        row = self._one("SELECT * FROM trips WHERE id = ?", trip_id)
        return _trip(row) if row else None

    def insert_trip(self, title: str, description: str, starts_at: str, places: int) -> int:
        """Returns the new id."""
        return self._insert(
            "INSERT INTO trips (title, description, starts_at, places) VALUES (?, ?, ?, ?)",
            title, description, starts_at, places)

    def save_trip(self, trip: Trip) -> None:
        """Write every field of an existing trip."""
        self._run(
            "UPDATE trips SET title = ?, description = ?, starts_at = ?, places = ?,"
            " cancelled = ? WHERE id = ?", trip.title, trip.description, trip.starts_at,
            trip.places, int(trip.cancelled), trip.id)

    def trips_page(self, after: str, include_past: bool, limit: int, offset: int) -> list[Trip]:
        """Soonest first. Those starting at or before `after` only if include_past."""
        return [_trip(row) for row in self._all(
            "SELECT * FROM trips WHERE ? OR starts_at > ? ORDER BY starts_at, id"
            " LIMIT ? OFFSET ?", include_past, after, limit, offset)]

    def upcoming_open_trips(self, now: str) -> list[Trip]:
        """Trips after `now` that are not cancelled."""
        return [_trip(row) for row in self._all(
            "SELECT * FROM trips WHERE NOT cancelled AND starts_at > ?", now)]

    def open_trips_booked_by(self, member_id: int, now: str) -> list[Trip]:
        """Upcoming open trips on which the member has a booking."""
        return [_trip(row) for row in self._all(
            "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id"
            " WHERE b.member_id = ? AND NOT t.cancelled AND t.starts_at > ?", member_id, now)]

    def set_contacts(self, trip_id: int, member_ids: list[int]) -> None:
        """Replace the trip's contacts."""
        self._run("DELETE FROM contacts WHERE trip_id = ?", trip_id)
        for member_id in set(member_ids):
            self._run("INSERT INTO contacts VALUES (?, ?)", trip_id, member_id)

    def active_contacts(self, trip_id: int) -> list[Member]:
        """The trip's contacts who are still organisers."""
        return [_member(row) for row in self._all(
            f"SELECT {MEMBER_COLUMNS} FROM contacts c JOIN members m ON m.id = c.member_id"
            " WHERE c.trip_id = ? AND m.active AND m.organiser ORDER BY m.id", trip_id)]

    # --- bookings and reminders --------------------------------------------

    def bookings(self, trip_id: int, status: BookingStatus) -> list[Booking]:
        """In queue order (waiting) or the order places were given (going)."""
        return [_booking(row) for row in self._all(
            f"SELECT b.trip_id, b.status, b.guests, b.seq, {MEMBER_COLUMNS} FROM bookings b"
            " JOIN members m ON m.id = b.member_id"
            " WHERE b.trip_id = ? AND b.status = ? ORDER BY b.seq", trip_id, status.value)]

    def booking(self, trip_id: int, member_id: int) -> Booking | None:
        """None if the member has no booking on the trip."""
        row = self._one(
            f"SELECT b.trip_id, b.status, b.guests, b.seq, {MEMBER_COLUMNS} FROM bookings b"
            " JOIN members m ON m.id = b.member_id"
            " WHERE b.trip_id = ? AND b.member_id = ?", trip_id, member_id)
        return _booking(row) if row else None

    def _next_seq(self) -> int:
        row = self._one("SELECT COALESCE(MAX(seq), 0) + 1 FROM bookings")
        assert row is not None
        return int(row[0])

    def insert_booking(self, trip_id: int, member_id: int, status: BookingStatus,
                       guests: tuple[str, ...]) -> None:
        """Add at the back. Raises sqlite3.IntegrityError if one exists."""
        self._run(
            "INSERT INTO bookings (trip_id, member_id, status, guests, seq)"
            " VALUES (?, ?, ?, ?, ?)",
            trip_id, member_id, status.value, json.dumps(list(guests)), self._next_seq())

    def set_guests(self, trip_id: int, member_id: int, guests: tuple[str, ...]) -> None:
        """Replace the guests on a booking."""
        self._run("UPDATE bookings SET guests = ? WHERE trip_id = ? AND member_id = ?",
                  json.dumps(list(guests)), trip_id, member_id)

    def give_place(self, trip_id: int, member_id: int) -> None:
        """Move a booking to going, after those already there."""
        self._run(
            "UPDATE bookings SET status = ?, seq = ? WHERE trip_id = ? AND member_id = ?",
            BookingStatus.GOING.value, self._next_seq(), trip_id, member_id)

    def delete_booking(self, trip_id: int, member_id: int) -> None:
        """Does nothing if there is none."""
        self._run("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)

    def record_reminder(self, trip_id: int, member_id: int, starts_at: str) -> bool:
        """True the first time only, for this member and trip time."""
        return self._run("INSERT OR IGNORE INTO reminders VALUES (?, ?, ?)",
                         trip_id, member_id, starts_at).rowcount == 1

    # --- mail --------------------------------------------------------------

    def insert_mail(self, mail_id: str, recipient: str, kind: MailKind,
                    context: dict[str, str], reply_to: list[str], created_at: str,
                    expires_at: str | None, request_id: str) -> None:
        """Queue one email, due at once."""
        self._run(
            "INSERT INTO mail (id, recipient, kind, context, reply_to, created_at, expires_at,"
            " next_attempt_at, request_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            mail_id, recipient, kind.value, json.dumps(context), json.dumps(reply_to),
            created_at, expires_at, created_at, request_id)

    def due_mail(self, now: str, limit: int) -> list[QueuedMail]:
        """Pending mail whose next attempt is due, oldest first."""
        return [_mail(row) for row in self._all(
            "SELECT * FROM mail WHERE state = ? AND next_attempt_at <= ?"
            " ORDER BY created_at, rowid LIMIT ?", MailState.PENDING.value, now, limit)]

    def record_attempt(self, mail_id: str, state: MailState, subject: str, error: str,
                       attempts: int, next_attempt_at: str) -> None:
        """Save the outcome of trying to send."""
        self._run(
            "UPDATE mail SET state = ?, subject = ?, error = ?, attempts = ?,"
            " next_attempt_at = ? WHERE id = ?",
            state.value, subject, error, attempts, next_attempt_at, mail_id)
        # Failed mail is kept in full. Sent mail and login links have no reason to linger.
        self._run(
            "UPDATE mail SET context = '{}' WHERE id = ? AND (state = ? OR"
            " (state = ? AND kind = ?))", mail_id, MailState.SENT.value,
            MailState.FAILED.value, MailKind.LOGIN.value)

    def troubled_mail(self, limit: int, offset: int) -> list[QueuedMail]:
        """Given up, or still being retried after an error. Newest first."""
        return [_mail(row) for row in self._all(
            "SELECT * FROM mail WHERE state = ? OR (state = ? AND error != '')"
            " ORDER BY created_at DESC, rowid DESC LIMIT ? OFFSET ?",
            MailState.FAILED.value, MailState.PENDING.value, limit, offset)]

    def purge_mail(self, state: MailState, created_before: str) -> None:
        """Delete old mail in one state."""
        self._run("DELETE FROM mail WHERE state = ? AND created_at < ?",
                  state.value, created_before)

    def withdraw_pending_mail(self, recipient: str) -> None:
        """Delete unsent mail to an address."""
        self._run("DELETE FROM mail WHERE state = ? AND recipient = ?",
                  MailState.PENDING.value, recipient)

    # --- logging in --------------------------------------------------------

    def count_login_requests(self, email_key: str, since: str) -> int:
        """Also forgets requests made at or before `since`."""
        self._run("DELETE FROM login_requests WHERE at <= ?", since)
        row = self._one("SELECT COUNT(*) FROM login_requests WHERE email_key = ?", email_key)
        assert row is not None
        return int(row[0])

    def add_login_request(self, email_key: str, at: str) -> None:
        """Count one request for a link."""
        self._run("INSERT INTO login_requests VALUES (?, ?)", email_key, at)

    def add_login_token(self, token_hash: str, member_id: int, expires_at: str) -> None:
        """Store the hash of an emailed token."""
        self._run("INSERT INTO login_tokens VALUES (?, ?, ?)", token_hash, member_id, expires_at)

    def member_for_login_token(self, token_hash: str, now: str) -> Member | None:
        """The current member for an unexpired token, or None."""
        row = self._one(
            f"SELECT {MEMBER_COLUMNS} FROM login_tokens t JOIN members m ON m.id = t.member_id"
            " WHERE t.token_hash = ? AND t.expires_at > ? AND m.active", token_hash, now)
        return _member(row) if row else None

    def add_session(self, token_hash: str, member_id: int, now: str, expires_at: str) -> None:
        """Also clears out sessions that have run out."""
        self._run("DELETE FROM sessions WHERE expires_at <= ?", now)
        self._run("INSERT INTO sessions VALUES (?, ?, ?)", token_hash, member_id, expires_at)

    def member_for_session(self, token_hash: str, now: str) -> Member | None:
        """The current member for an unexpired session, or None."""
        row = self._one(
            f"SELECT {MEMBER_COLUMNS} FROM sessions s JOIN members m ON m.id = s.member_id"
            " WHERE s.token_hash = ? AND s.expires_at > ? AND m.active", token_hash, now)
        return _member(row) if row else None

    def delete_session(self, token_hash: str) -> None:
        """Log one session out."""
        self._run("DELETE FROM sessions WHERE token_hash = ?", token_hash)

    def delete_all_logins(self, member_id: int) -> None:
        """End a member's sessions and unused links."""
        self._run("DELETE FROM sessions WHERE member_id = ?", member_id)
        self._run("DELETE FROM login_tokens WHERE member_id = ?", member_id)

    # --- history -----------------------------------------------------------

    def add_log(self, at: str, actor_id: int | None, action: Action, member_id: int | None,
                trip_id: int | None, details: dict[str, object]) -> None:
        """Append to the history. `details` must be JSON-serialisable."""
        self._run(
            "INSERT INTO log (at, actor_id, action, member_id, trip_id, details)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            at, actor_id, action.value, member_id, trip_id, json.dumps(details))

    def log_page(self, trip_id: int | None, member_id: int | None, limit: int,
                 offset: int) -> list[LogEntry]:
        """Newest first, optionally for one trip or one member."""
        rows = self._all(
            "SELECT l.at, l.actor_id, a.name AS actor_name, l.action, l.member_id,"
            " m.name AS member_name, l.trip_id, t.title AS trip_title, l.details FROM log l"
            " LEFT JOIN members a ON a.id = l.actor_id"
            " LEFT JOIN members m ON m.id = l.member_id"
            " LEFT JOIN trips t ON t.id = l.trip_id"
            " WHERE (?1 IS NULL OR l.trip_id = ?1) AND (?2 IS NULL OR l.member_id = ?2)"
            " ORDER BY l.id DESC LIMIT ?3 OFFSET ?4", trip_id, member_id, limit, offset)
        return [LogEntry(row["at"], row["actor_id"], row["actor_name"], row["action"],
                         row["member_id"], row["member_name"], row["trip_id"],
                         row["trip_title"], json.loads(row["details"])) for row in rows]
