"""SQLite storage. All access happens inside ``Database.transaction()``.

Every ``Records`` method raises sqlite3.Error if the database fails, and
StoredDataError if a row holds something of the wrong type.
"""

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from club.errors import StoredDataError
from club.models import Booking, BookingStatus, Email, MailKind, Member, Trip

_SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
    phone TEXT NOT NULL, organiser INTEGER NOT NULL, active INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, starts_at INTEGER NOT NULL,
    places INTEGER NOT NULL, cancelled INTEGER NOT NULL DEFAULT 0,
    empty_alert_sent INTEGER NOT NULL DEFAULT 0, request_key TEXT UNIQUE);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL REFERENCES trips, member_id INTEGER NOT NULL REFERENCES members,
    PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT, trip_id INTEGER NOT NULL REFERENCES trips,
    member_id INTEGER NOT NULL REFERENCES members, guest_name TEXT, status TEXT NOT NULL,
    UNIQUE (trip_id, member_id));
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL REFERENCES trips, member_id INTEGER NOT NULL REFERENCES members,
    PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS login_tokens (
    digest TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    digest TEXT PRIMARY KEY, member_id INTEGER NOT NULL, expires_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS login_requests (email TEXT NOT NULL, at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT, recipient TEXT NOT NULL, subject TEXT NOT NULL,
    body TEXT NOT NULL, kind TEXT NOT NULL);
"""

_BOOKINGS = (
    "SELECT b.id AS booking_id, b.trip_id, b.guest_name, b.status, m.* "
    "FROM bookings b JOIN members m ON m.id = b.member_id "
)


def _int(row: sqlite3.Row, column: str) -> int:
    value: object = row[column]
    if not isinstance(value, int):
        raise StoredDataError(f"column {column} is not a number")
    return value


def _str(row: sqlite3.Row, column: str) -> str:
    value: object = row[column]
    if not isinstance(value, str):
        raise StoredDataError(f"column {column} is not text")
    return value


def _member(row: sqlite3.Row) -> Member:
    return Member(
        id=_int(row, "id"),
        email=_str(row, "email"),
        name=_str(row, "name"),
        phone=_str(row, "phone"),
        organiser=bool(_int(row, "organiser")),
        active=bool(_int(row, "active")),
    )


def _trip(row: sqlite3.Row) -> Trip:
    return Trip(
        id=_int(row, "id"),
        title=_str(row, "title"),
        starts_at=datetime.fromtimestamp(_int(row, "starts_at"), UTC),
        places=_int(row, "places"),
        cancelled=bool(_int(row, "cancelled")),
        empty_alert_sent=bool(_int(row, "empty_alert_sent")),
    )


def _booking(row: sqlite3.Row) -> Booking:
    guest: object = row["guest_name"]
    return Booking(
        id=_int(row, "booking_id"),
        trip_id=_int(row, "trip_id"),
        member=_member(row),
        guest_name=None if guest is None else _str(row, "guest_name"),
        status=BookingStatus(_str(row, "status")),
    )


class Database:
    def __init__(self, path: Path) -> None:
        """Create the tables if needed. Raises sqlite3.Error if the file cannot be used."""
        self._path = path
        self._lock = threading.RLock()
        with self._lock:
            connection = sqlite3.connect(path, timeout=5)
            try:
                connection.executescript(_SCHEMA)
            finally:
                connection.close()

    @contextmanager
    def transaction(self) -> Iterator["Records"]:
        """One exclusive unit of work: committed on success, rolled back on any error.

        Raises sqlite3.Error if the database cannot be opened, locked or committed.
        """
        with self._lock:
            connection = sqlite3.connect(self._path, timeout=5, isolation_level=None)
            try:
                connection.row_factory = sqlite3.Row
                connection.execute("PRAGMA foreign_keys = ON")
                connection.execute("BEGIN IMMEDIATE")
                yield Records(connection)
                connection.execute("COMMIT")
            finally:
                connection.close()  # Closing without COMMIT rolls back.


class Records:
    """Queries within one transaction."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._db = connection

    def _one(self, sql: str, *values: object) -> sqlite3.Row | None:
        row: sqlite3.Row | None = self._db.execute(sql, values).fetchone()
        return row

    def _all(self, sql: str, *values: object) -> list[sqlite3.Row]:
        return self._db.execute(sql, values).fetchall()

    def _count(self, sql: str, *values: object) -> int:
        row = self._one(sql, *values)
        if row is None:
            raise StoredDataError("a count returned no row")
        return _int(row, "n")

    def _insert(self, sql: str, *values: object) -> int:
        row_id = self._db.execute(sql, values).lastrowid
        if row_id is None:
            raise StoredDataError("an insert returned no id")
        return row_id

    # Members

    def member(self, member_id: int) -> Member | None:
        row = self._one("SELECT * FROM members WHERE id = ?", member_id)
        return None if row is None else _member(row)

    def member_by_email(self, email: str) -> Member | None:
        row = self._one("SELECT * FROM members WHERE email = ?", email)
        return None if row is None else _member(row)

    def member_count(self) -> int:
        return self._count("SELECT COUNT(*) AS n FROM members")

    def active_organiser_count(self) -> int:
        return self._count("SELECT COUNT(*) AS n FROM members WHERE organiser AND active")

    def add_member(self, email: str, name: str, phone: str, organiser: bool) -> int:
        return self._insert(
            "INSERT INTO members (email, name, phone, organiser, active) VALUES (?, ?, ?, ?, 1)",
            email,
            name,
            phone,
            organiser,
        )

    def reactivate_member(self, member_id: int, name: str, phone: str, organiser: bool) -> None:
        self._db.execute(
            "UPDATE members SET name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
            (name, phone, organiser, member_id),
        )

    def deactivate_member(self, member_id: int) -> None:
        """Switch the member off and end every way they have of being logged in."""
        for sql in (
            "UPDATE members SET active = 0 WHERE id = ?",
            "DELETE FROM sessions WHERE member_id = ?",
            "DELETE FROM login_tokens WHERE member_id = ?",
            "DELETE FROM contacts WHERE member_id = ?",
        ):
            self._db.execute(sql, (member_id,))

    # Login

    def login_request_counts(self, email: str, since: datetime) -> tuple[int, int]:
        """Drop requests before ``since``; return how many remain for this email and in all."""
        self._db.execute("DELETE FROM login_requests WHERE at < ?", (int(since.timestamp()),))
        return (
            self._count("SELECT COUNT(*) AS n FROM login_requests WHERE email = ?", email),
            self._count("SELECT COUNT(*) AS n FROM login_requests"),
        )

    def add_login_request(self, email: str, at: datetime) -> None:
        self._db.execute("INSERT INTO login_requests VALUES (?, ?)", (email, int(at.timestamp())))

    def add_login_token(self, digest: str, member_id: int, expires_at: datetime) -> None:
        self._db.execute(
            "INSERT INTO login_tokens VALUES (?, ?, ?)",
            (digest, member_id, int(expires_at.timestamp())),
        )

    def add_session(self, digest: str, member_id: int, expires_at: datetime) -> None:
        self._db.execute(
            "INSERT INTO sessions VALUES (?, ?, ?)",
            (digest, member_id, int(expires_at.timestamp())),
        )

    def delete_expired_logins(self, now: datetime) -> None:
        moment = (int(now.timestamp()),)
        self._db.execute("DELETE FROM login_tokens WHERE expires_at <= ?", moment)
        self._db.execute("DELETE FROM sessions WHERE expires_at <= ?", moment)

    def token_member(self, digest: str, now: datetime) -> Member | None:
        row = self._one(
            "SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id "
            "WHERE t.digest = ? AND t.expires_at > ? AND m.active",
            digest,
            int(now.timestamp()),
        )
        return None if row is None else _member(row)

    def session_member(self, digest: str, now: datetime) -> Member | None:
        row = self._one(
            "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
            "WHERE s.digest = ? AND s.expires_at > ? AND m.active",
            digest,
            int(now.timestamp()),
        )
        return None if row is None else _member(row)

    # Trips

    def trip(self, trip_id: int) -> Trip | None:
        row = self._one("SELECT * FROM trips WHERE id = ?", trip_id)
        return None if row is None else _trip(row)

    def trip_by_request_key(self, request_key: str) -> Trip | None:
        row = self._one("SELECT * FROM trips WHERE request_key = ?", request_key)
        return None if row is None else _trip(row)

    def trip_count(self) -> int:
        return self._count("SELECT COUNT(*) AS n FROM trips")

    def trips(self) -> list[Trip]:
        return [_trip(row) for row in self._all("SELECT * FROM trips ORDER BY starts_at, id")]

    def upcoming_trips(self, now: datetime) -> list[Trip]:
        """Trips that have not started and are not cancelled."""
        rows = self._all(
            "SELECT * FROM trips WHERE starts_at > ? AND NOT cancelled ORDER BY starts_at, id",
            int(now.timestamp()),
        )
        return [_trip(row) for row in rows]

    def add_trip(
        self, title: str, starts_at: datetime, places: int, request_key: str | None
    ) -> int:
        return self._insert(
            "INSERT INTO trips (title, starts_at, places, request_key) VALUES (?, ?, ?, ?)",
            title,
            int(starts_at.timestamp()),
            places,
            request_key,
        )

    def update_trip(self, trip: Trip) -> None:
        self._db.execute(
            "UPDATE trips SET title = ?, starts_at = ?, places = ?, cancelled = ?, "
            "empty_alert_sent = ? WHERE id = ?",
            (
                trip.title,
                int(trip.starts_at.timestamp()),
                trip.places,
                trip.cancelled,
                trip.empty_alert_sent,
                trip.id,
            ),
        )

    def contacts(self, trip_id: int) -> list[Member]:
        rows = self._all(
            "SELECT m.* FROM contacts c JOIN members m ON m.id = c.member_id "
            "WHERE c.trip_id = ? AND m.active AND m.organiser ORDER BY m.id",
            trip_id,
        )
        return [_member(row) for row in rows]

    def set_contacts(self, trip_id: int, member_ids: list[int]) -> None:
        self._db.execute("DELETE FROM contacts WHERE trip_id = ?", (trip_id,))
        self._db.executemany(
            "INSERT INTO contacts VALUES (?, ?)", [(trip_id, each) for each in member_ids]
        )

    # Bookings

    def bookings(self, trip_id: int) -> list[Booking]:
        """In the order they were made, which is the waiting list order."""
        rows = self._all(_BOOKINGS + "WHERE b.trip_id = ? ORDER BY b.id", trip_id)
        return [_booking(row) for row in rows]

    def booking(self, trip_id: int, member_id: int) -> Booking | None:
        row = self._one(_BOOKINGS + "WHERE b.trip_id = ? AND b.member_id = ?", trip_id, member_id)
        return None if row is None else _booking(row)

    def add_booking(
        self, trip_id: int, member_id: int, guest_name: str | None, status: BookingStatus
    ) -> None:
        self._db.execute(
            "INSERT INTO bookings (trip_id, member_id, guest_name, status) VALUES (?, ?, ?, ?)",
            (trip_id, member_id, guest_name, status.value),
        )

    def set_guest(self, booking_id: int, guest_name: str | None) -> None:
        self._db.execute(
            "UPDATE bookings SET guest_name = ? WHERE id = ?", (guest_name, booking_id)
        )

    def set_going(self, booking_id: int) -> None:
        self._db.execute(
            "UPDATE bookings SET status = ? WHERE id = ?",
            (BookingStatus.GOING.value, booking_id),
        )

    def delete_booking(self, booking_id: int) -> None:
        self._db.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))

    # Reminders

    def reminded(self, trip_id: int, member_id: int) -> bool:
        sql = "SELECT COUNT(*) AS n FROM reminders WHERE trip_id = ? AND member_id = ?"
        return self._count(sql, trip_id, member_id) > 0

    def mark_reminded(self, trip_id: int, member_id: int) -> None:
        self._db.execute("INSERT INTO reminders VALUES (?, ?)", (trip_id, member_id))

    def forget_reminders(self, trip_id: int) -> None:
        self._db.execute("DELETE FROM reminders WHERE trip_id = ?", (trip_id,))

    # Outbox

    def queue_email(self, email: Email) -> None:
        """Queue an email so that it is sent only if this transaction commits."""
        self._db.execute(
            "INSERT INTO outbox (recipient, subject, body, kind) VALUES (?, ?, ?, ?)",
            (email.to, email.subject, email.body, email.kind.value),
        )

    def queued_emails(self, limit: int) -> list[tuple[int, Email]]:
        rows = self._all("SELECT * FROM outbox ORDER BY id LIMIT ?", limit)
        return [
            (
                _int(row, "id"),
                Email(
                    _str(row, "recipient"),
                    _str(row, "subject"),
                    _str(row, "body"),
                    MailKind(_str(row, "kind")),
                ),
            )
            for row in rows
        ]

    def delete_queued_email(self, email_id: int) -> None:
        self._db.execute("DELETE FROM outbox WHERE id = ?", (email_id,))
