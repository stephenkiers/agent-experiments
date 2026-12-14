"""SQLite storage. All access goes through `Store.transaction`, one at a time.

Every `Tx` method may raise sqlite3.Error (disk full, corrupt or locked database).
"""

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from walking.domain import Booking, BookingStatus, CredentialKind, MailKind, Member, Trip

_SCHEMA = """
CREATE TABLE IF NOT EXISTS member (
    id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
    phone TEXT NOT NULL, organiser INTEGER NOT NULL, active INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS trip (
    id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, starts_at INTEGER NOT NULL,
    places INTEGER NOT NULL, cancelled INTEGER NOT NULL DEFAULT 0,
    alerted INTEGER NOT NULL DEFAULT 0, creator_id INTEGER NOT NULL REFERENCES member(id),
    request_key TEXT, UNIQUE (creator_id, request_key));
CREATE TABLE IF NOT EXISTS trip_contact (
    trip_id INTEGER NOT NULL REFERENCES trip(id),
    member_id INTEGER NOT NULL REFERENCES member(id), PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS booking (
    trip_id INTEGER NOT NULL REFERENCES trip(id),
    member_id INTEGER NOT NULL REFERENCES member(id), guest_name TEXT, status TEXT NOT NULL,
    queue_no INTEGER NOT NULL, offered INTEGER NOT NULL, reminded INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id));
CREATE TABLE IF NOT EXISTS credential (
    digest TEXT PRIMARY KEY, kind TEXT NOT NULL, member_id INTEGER NOT NULL REFERENCES member(id),
    created_at INTEGER NOT NULL, expires_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT, recipient TEXT NOT NULL, subject TEXT NOT NULL,
    body TEXT NOT NULL, kind TEXT NOT NULL);
"""


@dataclass(frozen=True)
class Mail:
    recipient: str
    subject: str
    body: str
    kind: MailKind


def _stamp(moment: datetime) -> int:
    return int(moment.timestamp())


def _member(row: sqlite3.Row) -> Member:
    return Member(
        int(row["id"]),
        str(row["email"]),
        str(row["name"]),
        str(row["phone"]),
        bool(row["organiser"]),
        bool(row["active"]),
    )


def _trip(row: sqlite3.Row) -> Trip:
    return Trip(
        int(row["id"]),
        str(row["title"]),
        datetime.fromtimestamp(int(row["starts_at"]), UTC),
        int(row["places"]),
        bool(row["cancelled"]),
        bool(row["alerted"]),
    )


def _booking(row: sqlite3.Row) -> Booking:
    guest = row["guest_name"]
    return Booking(
        int(row["trip_id"]),
        int(row["member_id"]),
        None if guest is None else str(guest),
        BookingStatus(row["status"]),
        int(row["queue_no"]),
        bool(row["offered"]),
        bool(row["reminded"]),
    )


class Tx:
    """The queries available inside one transaction."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._db = connection

    def _inserted_id(self, cursor: sqlite3.Cursor) -> int:
        if cursor.lastrowid is None:
            raise sqlite3.DatabaseError("insert returned no id")
        return cursor.lastrowid

    # Members

    def member(self, member_id: int) -> Member | None:
        row = self._db.execute("SELECT * FROM member WHERE id = ?", (member_id,)).fetchone()
        return None if row is None else _member(row)

    def member_by_email(self, email: str) -> Member | None:
        row = self._db.execute("SELECT * FROM member WHERE email = ?", (email,)).fetchone()
        return None if row is None else _member(row)

    def has_members(self) -> bool:
        return self._db.execute("SELECT 1 FROM member LIMIT 1").fetchone() is not None

    def active_organisers(self) -> int:
        row = self._db.execute(
            "SELECT COUNT(*) FROM member WHERE organiser = 1 AND active = 1"
        ).fetchone()
        return int(row[0])

    def add_member(self, email: str, name: str, phone: str, organiser: bool) -> int:
        return self._inserted_id(
            self._db.execute(
                "INSERT INTO member (email, name, phone, organiser, active)"
                " VALUES (?, ?, ?, ?, 1)",
                (email, name, phone, organiser),
            )
        )

    def save_member(self, member: Member) -> None:
        self._db.execute(
            "UPDATE member SET name = ?, phone = ?, organiser = ?, active = ? WHERE id = ?",
            (member.name, member.phone, member.organiser, member.active, member.id),
        )

    # Trips

    def trip(self, trip_id: int) -> Trip | None:
        row = self._db.execute("SELECT * FROM trip WHERE id = ?", (trip_id,)).fetchone()
        return None if row is None else _trip(row)

    def trips(self, after: datetime | None, limit: int) -> list[Trip]:
        """Trips starting after `after` (or all), latest `limit` of them, earliest first."""
        floor = -(2**62) if after is None else _stamp(after)
        rows = self._db.execute(
            "SELECT * FROM trip WHERE starts_at > ? ORDER BY starts_at DESC, id DESC LIMIT ?",
            (floor, limit),
        ).fetchall()
        return [_trip(row) for row in reversed(rows)]

    def open_trip_ids(self, now: datetime) -> list[int]:
        rows = self._db.execute(
            "SELECT id FROM trip WHERE cancelled = 0 AND starts_at > ? ORDER BY starts_at",
            (_stamp(now),),
        ).fetchall()
        return [int(row["id"]) for row in rows]

    def trip_by_request_key(self, creator_id: int, key: str) -> Trip | None:
        row = self._db.execute(
            "SELECT * FROM trip WHERE creator_id = ? AND request_key = ?", (creator_id, key)
        ).fetchone()
        return None if row is None else _trip(row)

    def add_trip(
        self, title: str, starts_at: datetime, places: int, creator_id: int, key: str | None
    ) -> int:
        return self._inserted_id(
            self._db.execute(
                "INSERT INTO trip (title, starts_at, places, creator_id, request_key)"
                " VALUES (?, ?, ?, ?, ?)",
                (title, _stamp(starts_at), places, creator_id, key),
            )
        )

    def save_trip(self, trip: Trip) -> None:
        self._db.execute(
            "UPDATE trip SET title = ?, starts_at = ?, places = ?, cancelled = ?, alerted = ?"
            " WHERE id = ?",
            (
                trip.title,
                _stamp(trip.starts_at),
                trip.places,
                trip.cancelled,
                trip.alerted,
                trip.id,
            ),
        )

    def contacts(self, trip_id: int) -> list[Member]:
        """The trip's contacts who are still active organisers."""
        rows = self._db.execute(
            "SELECT member.* FROM trip_contact JOIN member ON member.id = member_id"
            " WHERE trip_id = ? AND active = 1 AND organiser = 1 ORDER BY member.id",
            (trip_id,),
        ).fetchall()
        return [_member(row) for row in rows]

    def set_contacts(self, trip_id: int, member_ids: list[int]) -> None:
        self._db.execute("DELETE FROM trip_contact WHERE trip_id = ?", (trip_id,))
        self._db.executemany(
            "INSERT INTO trip_contact (trip_id, member_id) VALUES (?, ?)",
            [(trip_id, member_id) for member_id in member_ids],
        )

    # Bookings

    def bookings(self, trip_id: int) -> list[Booking]:
        rows = self._db.execute(
            "SELECT * FROM booking WHERE trip_id = ? ORDER BY queue_no", (trip_id,)
        ).fetchall()
        return [_booking(row) for row in rows]

    def booked_trip_ids(self, member_id: int) -> list[int]:
        rows = self._db.execute(
            "SELECT trip_id FROM booking WHERE member_id = ?", (member_id,)
        ).fetchall()
        return [int(row["trip_id"]) for row in rows]

    def next_queue_no(self, trip_id: int) -> int:
        row = self._db.execute(
            "SELECT COALESCE(MAX(queue_no), 0) + 1 FROM booking WHERE trip_id = ?", (trip_id,)
        ).fetchone()
        return int(row[0])

    def save_booking(self, booking: Booking) -> None:
        """Insert the booking, or replace the member's booking on that trip."""
        self._db.execute(
            "INSERT OR REPLACE INTO booking (trip_id, member_id, guest_name, status, queue_no,"
            " offered, reminded) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                booking.trip_id,
                booking.member_id,
                booking.guest_name,
                booking.status.value,
                booking.queue_no,
                booking.offered,
                booking.reminded,
            ),
        )

    def delete_booking(self, trip_id: int, member_id: int) -> None:
        self._db.execute(
            "DELETE FROM booking WHERE trip_id = ? AND member_id = ?", (trip_id, member_id)
        )

    # Login tokens and sessions, stored only as digests

    def add_credential(
        self,
        digest: str,
        kind: CredentialKind,
        member_id: int,
        now: datetime,
        expires_at: datetime,
    ) -> None:
        self._db.execute("DELETE FROM credential WHERE expires_at <= ?", (_stamp(now),))
        self._db.execute(
            "INSERT INTO credential (digest, kind, member_id, created_at, expires_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (digest, kind.value, member_id, _stamp(now), _stamp(expires_at)),
        )

    def credential_owner(self, digest: str, kind: CredentialKind, now: datetime) -> Member | None:
        """The active member holding this unexpired credential."""
        row = self._db.execute(
            "SELECT member.* FROM credential JOIN member ON member.id = member_id"
            " WHERE digest = ? AND kind = ? AND expires_at > ? AND active = 1",
            (digest, kind.value, _stamp(now)),
        ).fetchone()
        return None if row is None else _member(row)

    def credentials_since(self, member_id: int, kind: CredentialKind, since: datetime) -> int:
        row = self._db.execute(
            "SELECT COUNT(*) FROM credential"
            " WHERE member_id = ? AND kind = ? AND created_at > ?",
            (member_id, kind.value, _stamp(since)),
        ).fetchone()
        return int(row[0])

    def keep_newest_credentials(self, member_id: int, kind: CredentialKind, keep: int) -> None:
        self._db.execute(
            "DELETE FROM credential WHERE member_id = ? AND kind = ? AND digest NOT IN ("
            "SELECT digest FROM credential WHERE member_id = ? AND kind = ?"
            " ORDER BY created_at DESC, rowid DESC LIMIT ?)",
            (member_id, kind.value, member_id, kind.value, keep),
        )

    def delete_credentials(self, member_id: int) -> None:
        self._db.execute("DELETE FROM credential WHERE member_id = ?", (member_id,))

    # Mail waiting to be delivered

    def queue_mail(self, mail: Mail) -> None:
        self._db.execute(
            "INSERT INTO mail (recipient, subject, body, kind) VALUES (?, ?, ?, ?)",
            (mail.recipient, mail.subject, mail.body, mail.kind.value),
        )

    def queued_mail(self, limit: int) -> list[tuple[int, Mail]]:
        rows = self._db.execute("SELECT * FROM mail ORDER BY id LIMIT ?", (limit,)).fetchall()
        return [
            (
                int(row["id"]),
                Mail(
                    str(row["recipient"]),
                    str(row["subject"]),
                    str(row["body"]),
                    MailKind(row["kind"]),
                ),
            )
            for row in rows
        ]

    def delete_mail(self, mail_id: int) -> None:
        self._db.execute("DELETE FROM mail WHERE id = ?", (mail_id,))


class Store:
    def __init__(self, data_dir: Path) -> None:
        """Open or create the database under `data_dir`.

        Raises OSError if the folder cannot be made, sqlite3.Error if the database cannot.
        """
        data_dir.mkdir(parents=True, exist_ok=True)
        self._path = data_dir / "club.sqlite3"
        self._lock = threading.Lock()
        connection = self._connect()
        try:
            connection.executescript(_SCHEMA)
        finally:
            connection.close()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._path, timeout=10, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @contextmanager
    def transaction(self) -> Iterator[Tx]:
        """Run the block atomically: committed if it returns, rolled back if it raises.

        Not re-entrant. Raises sqlite3.Error if the database fails.
        """
        with self._lock:
            connection = self._connect()
            try:
                connection.execute("BEGIN IMMEDIATE")
                yield Tx(connection)
                connection.execute("COMMIT")
            finally:
                # Closing an uncommitted connection rolls the transaction back.
                connection.close()
