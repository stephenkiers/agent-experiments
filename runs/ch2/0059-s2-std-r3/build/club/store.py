"""SQLite storage. All reading and writing happens inside ``Store.transaction()``."""

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import datetime
from enum import Enum
from pathlib import Path

from club.models import Booking, BookingStatus, Mail, MailKind, Member, Trip

_SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
    phone TEXT NOT NULL, organiser INTEGER NOT NULL, active INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS credentials (
    digest TEXT PRIMARY KEY, kind TEXT NOT NULL, member_id INTEGER NOT NULL REFERENCES members,
    created_at TEXT NOT NULL, expires_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, starts_at TEXT NOT NULL,
    places INTEGER NOT NULL, cancelled INTEGER NOT NULL, empty_place_alerted INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL REFERENCES trips, member_id INTEGER NOT NULL REFERENCES members,
    PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT, trip_id INTEGER NOT NULL REFERENCES trips,
    member_id INTEGER NOT NULL REFERENCES members, status TEXT NOT NULL, guest_name TEXT,
    UNIQUE (trip_id, member_id));
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL REFERENCES trips, member_id INTEGER NOT NULL REFERENCES members,
    PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS trip_requests (
    member_id INTEGER NOT NULL REFERENCES members, request_key TEXT NOT NULL,
    fingerprint TEXT NOT NULL, trip_id INTEGER NOT NULL REFERENCES trips,
    PRIMARY KEY (member_id, request_key));
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT, recipient TEXT NOT NULL, subject TEXT NOT NULL,
    body TEXT NOT NULL, kind TEXT NOT NULL);
"""

Row = tuple[object, ...]
Value = str | int | None


class CredentialKind(Enum):
    LOGIN_LINK = "login_link"
    SESSION = "session"


def _int(value: object) -> int:
    if not isinstance(value, int):
        raise sqlite3.DataError("expected a number in the database")
    return value


def _str(value: object) -> str:
    if not isinstance(value, str):
        raise sqlite3.DataError("expected text in the database")
    return value


def _stamp(moment: datetime) -> str:
    # Callers pass UTC to the whole second, so these strings sort in time order.
    return moment.isoformat(timespec="seconds")


def _member(row: Row) -> Member:
    return Member(
        _int(row[0]), _str(row[1]), _str(row[2]), _str(row[3]), bool(row[4]), bool(row[5])
    )


def _trip(row: Row) -> Trip:
    return Trip(
        _int(row[0]),
        _str(row[1]),
        datetime.fromisoformat(_str(row[2])),
        _int(row[3]),
        bool(row[4]),
        bool(row[5]),
    )


def _booking(row: Row) -> Booking:
    guest = None if row[4] is None else _str(row[4])
    return Booking(_int(row[0]), _int(row[1]), _int(row[2]), BookingStatus(_str(row[3])), guest)


class Transaction:
    """Queries within one transaction. Every method raises sqlite3.Error on failure."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._db = connection

    def _rows(self, sql: str, *values: Value) -> list[Row]:
        with closing(self._db.execute(sql, values)) as cursor:
            return list(cursor.fetchall())

    def _write(self, sql: str, *values: Value) -> None:
        with closing(self._db.execute(sql, values)):
            pass

    def _insert(self, sql: str, *values: Value) -> int:
        with closing(self._db.execute(sql, values)) as cursor:
            return _int(cursor.lastrowid)

    # Members

    def member(self, member_id: int) -> Member | None:
        rows = self._rows("SELECT * FROM members WHERE id = ?", member_id)
        return _member(rows[0]) if rows else None

    def member_by_email(self, email: str) -> Member | None:
        rows = self._rows("SELECT * FROM members WHERE email = ?", email)
        return _member(rows[0]) if rows else None

    def count_members(self) -> int:
        return _int(self._rows("SELECT COUNT(*) FROM members")[0][0])

    def count_active_members(self) -> int:
        return _int(self._rows("SELECT COUNT(*) FROM members WHERE active = 1")[0][0])

    def count_active_organisers(self) -> int:
        sql = "SELECT COUNT(*) FROM members WHERE active = 1 AND organiser = 1"
        return _int(self._rows(sql)[0][0])

    def add_member(self, email: str, name: str, phone: str, organiser: bool) -> int:
        return self._insert(
            "INSERT INTO members (email, name, phone, organiser, active) VALUES (?, ?, ?, ?, 1)",
            email,
            name,
            phone,
            int(organiser),
        )

    def save_member(self, member: Member) -> None:
        self._write(
            "UPDATE members SET name = ?, phone = ?, organiser = ?, active = ? WHERE id = ?",
            member.name,
            member.phone,
            int(member.organiser),
            int(member.active),
            member.id,
        )

    # Login links and sessions, stored only as digests

    def add_credential(
        self,
        kind: CredentialKind,
        digest: str,
        member_id: int,
        now: datetime,
        expires_at: datetime,
        keep: int,
    ) -> None:
        """Store a credential, keeping only the member's newest ``keep`` of that kind."""
        self._write(
            "INSERT INTO credentials VALUES (?, ?, ?, ?, ?)",
            digest,
            kind.value,
            member_id,
            _stamp(now),
            _stamp(expires_at),
        )
        self._write(
            "DELETE FROM credentials WHERE member_id = ? AND kind = ? AND digest NOT IN "
            "(SELECT digest FROM credentials WHERE member_id = ? AND kind = ? "
            "ORDER BY created_at DESC, rowid DESC LIMIT ?)",
            member_id,
            kind.value,
            member_id,
            kind.value,
            keep,
        )

    def credential_owner(self, kind: CredentialKind, digest: str, now: datetime) -> Member | None:
        """The active member holding an unexpired credential."""
        rows = self._rows(
            "SELECT m.* FROM members m JOIN credentials c ON c.member_id = m.id "
            "WHERE c.kind = ? AND c.digest = ? AND c.expires_at > ? AND m.active = 1",
            kind.value,
            digest,
            _stamp(now),
        )
        return _member(rows[0]) if rows else None

    def count_credentials_since(self, kind: CredentialKind, member_id: int, since: datetime) -> int:
        rows = self._rows(
            "SELECT COUNT(*) FROM credentials WHERE kind = ? AND member_id = ? AND created_at > ?",
            kind.value,
            member_id,
            _stamp(since),
        )
        return _int(rows[0][0])

    def revoke_credentials(self, member_id: int) -> None:
        self._write("DELETE FROM credentials WHERE member_id = ?", member_id)

    def purge_expired_credentials(self, now: datetime) -> None:
        self._write("DELETE FROM credentials WHERE expires_at <= ?", _stamp(now))

    # Trips

    def trip(self, trip_id: int) -> Trip | None:
        rows = self._rows("SELECT * FROM trips WHERE id = ?", trip_id)
        return _trip(rows[0]) if rows else None

    def upcoming_trips(self, now: datetime) -> list[Trip]:
        sql = "SELECT * FROM trips WHERE starts_at > ? ORDER BY starts_at, id"
        return [_trip(r) for r in self._rows(sql, _stamp(now))]

    def past_trips(self, now: datetime, limit: int) -> list[Trip]:
        """The most recent ``limit`` trips that have started, oldest first."""
        sql = "SELECT * FROM trips WHERE starts_at <= ? ORDER BY starts_at DESC, id DESC LIMIT ?"
        return [_trip(r) for r in reversed(self._rows(sql, _stamp(now), limit))]

    def add_trip(self, title: str, starts_at: datetime, places: int) -> int:
        return self._insert(
            "INSERT INTO trips (title, starts_at, places, cancelled, empty_place_alerted) "
            "VALUES (?, ?, ?, 0, 0)",
            title,
            _stamp(starts_at),
            places,
        )

    def save_trip(self, trip: Trip) -> None:
        self._write(
            "UPDATE trips SET title = ?, starts_at = ?, places = ?, cancelled = ?, "
            "empty_place_alerted = ? WHERE id = ?",
            trip.title,
            _stamp(trip.starts_at),
            trip.places,
            int(trip.cancelled),
            int(trip.empty_place_alerted),
            trip.id,
        )

    def contacts(self, trip_id: int) -> list[Member]:
        """The trip's contacts who are still active organisers."""
        rows = self._rows(
            "SELECT m.* FROM members m JOIN contacts c ON c.member_id = m.id "
            "WHERE c.trip_id = ? AND m.active = 1 AND m.organiser = 1 ORDER BY m.id",
            trip_id,
        )
        return [_member(r) for r in rows]

    def set_contacts(self, trip_id: int, member_ids: tuple[int, ...]) -> None:
        self._write("DELETE FROM contacts WHERE trip_id = ?", trip_id)
        for member_id in member_ids:
            self._write("INSERT INTO contacts VALUES (?, ?)", trip_id, member_id)

    def remove_as_contact(self, member_id: int) -> None:
        self._write("DELETE FROM contacts WHERE member_id = ?", member_id)

    def trip_request(self, member_id: int, key: str) -> tuple[str, int] | None:
        """The fingerprint and trip id recorded for an Idempotency-Key."""
        rows = self._rows(
            "SELECT fingerprint, trip_id FROM trip_requests "
            "WHERE member_id = ? AND request_key = ?",
            member_id,
            key,
        )
        return (_str(rows[0][0]), _int(rows[0][1])) if rows else None

    def add_trip_request(self, member_id: int, key: str, fingerprint: str, trip_id: int) -> None:
        self._write(
            "INSERT INTO trip_requests VALUES (?, ?, ?, ?)",
            member_id,
            key,
            fingerprint,
            trip_id,
        )

    # Bookings

    def bookings(self, trip_id: int) -> list[Booking]:
        rows = self._rows("SELECT * FROM bookings WHERE trip_id = ? ORDER BY id", trip_id)
        return [_booking(r) for r in rows]

    def add_booking(
        self, trip_id: int, member_id: int, status: BookingStatus, guest_name: str | None
    ) -> None:
        self._write(
            "INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
            trip_id,
            member_id,
            status.value,
            guest_name,
        )

    def save_booking(self, booking: Booking) -> None:
        self._write(
            "UPDATE bookings SET status = ?, guest_name = ? WHERE id = ?",
            booking.status.value,
            booking.guest_name,
            booking.id,
        )

    def delete_booking(self, booking_id: int) -> None:
        self._write("DELETE FROM bookings WHERE id = ?", booking_id)

    # Reminders

    def was_reminded(self, trip_id: int, member_id: int) -> bool:
        sql = "SELECT 1 FROM reminders WHERE trip_id = ? AND member_id = ?"
        return bool(self._rows(sql, trip_id, member_id))

    def mark_reminded(self, trip_id: int, member_id: int) -> None:
        self._write("INSERT INTO reminders VALUES (?, ?)", trip_id, member_id)

    def forget_reminders(self, trip_id: int) -> None:
        self._write("DELETE FROM reminders WHERE trip_id = ?", trip_id)

    # Mail waiting to be sent

    def queue_mail(self, mail: Mail) -> None:
        self._write(
            "INSERT INTO mail (recipient, subject, body, kind) VALUES (?, ?, ?, ?)",
            mail.to,
            mail.subject,
            mail.body,
            mail.kind.value,
        )

    def queued_mail(self, limit: int) -> list[tuple[int, Mail]]:
        rows = self._rows("SELECT * FROM mail ORDER BY id LIMIT ?", limit)
        return [
            (_int(r[0]), Mail(_str(r[1]), _str(r[2]), _str(r[3]), MailKind(_str(r[4]))))
            for r in rows
        ]

    def unqueue_mail(self, mail_id: int) -> None:
        self._write("DELETE FROM mail WHERE id = ?", mail_id)


class Store:
    def __init__(self, path: Path) -> None:
        """Open or create the database. Raises sqlite3.Error if it cannot."""
        self._path = path
        self._lock = threading.Lock()
        with closing(self._connect()) as db:
            db.executescript(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self._path, timeout=5, isolation_level=None)
        db.execute("PRAGMA foreign_keys = ON")
        return db

    @contextmanager
    def transaction(self) -> Iterator[Transaction]:
        """Run the block as one transaction, one at a time.

        Commits if the block finishes; any exception rolls everything back and is passed on.
        Raises sqlite3.Error if the database fails or stays locked.
        """
        with self._lock, closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            # Closing a connection with an open transaction rolls it back.
            yield Transaction(db)
            db.execute("COMMIT")
