"""Booking records and which reminders have gone."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from typing import List, Optional, Sequence

from .. import clock
from ..models import Booking, BookingStatus, Entry, Trip
from .members import to_member


def _to_booking(row: sqlite3.Row) -> Booking:
    return Booking(row["trip_id"], row["member_id"], BookingStatus(row["status"]),
                   tuple(json.loads(row["guests"])), row["queue_no"])


def live(conn: sqlite3.Connection, trip_id: int, member_id: int) -> Optional[Booking]:
    """The member's booking on the trip unless they are out, else None."""
    row = conn.execute(
        "SELECT * FROM bookings WHERE trip_id = ? AND member_id = ? AND status != ?",
        (trip_id, member_id, BookingStatus.OUT)).fetchone()
    return _to_booking(row) if row else None


def entries_with_status(conn: sqlite3.Connection, trip_id: int,
                        status: BookingStatus) -> List[Entry]:
    """Bookings with their members, in the order they joined."""
    rows = conn.execute(
        "SELECT b.*, m.* FROM bookings b JOIN members m ON m.id = b.member_id"
        " WHERE b.trip_id = ? AND b.status = ? ORDER BY b.queue_no", (trip_id, status))
    return [Entry(_to_booking(row), to_member(row)) for row in rows]


def going_or_waiting(conn: sqlite3.Connection, trip_id: int) -> List[Entry]:
    """Everyone still in the club who has a place or is waiting for one."""
    rows = conn.execute(
        "SELECT b.*, m.* FROM bookings b JOIN members m ON m.id = b.member_id"
        " WHERE b.trip_id = ? AND b.status != ? AND m.active ORDER BY b.queue_no",
        (trip_id, BookingStatus.OUT))
    return [Entry(_to_booking(row), to_member(row)) for row in rows]


def places_taken(conn: sqlite3.Connection, trip_id: int) -> int:
    """Places held, guests included."""
    rows = conn.execute("SELECT * FROM bookings WHERE trip_id = ? AND status = ?",
                        (trip_id, BookingStatus.GOING))
    return sum(_to_booking(row).party_size for row in rows)


def join(conn: sqlite3.Connection, trip_id: int, member_id: int, status: BookingStatus,
         guests: Sequence[str]) -> None:
    """A new booking at the back of the queue, replacing one that was dropped."""
    conn.execute(
        "INSERT OR REPLACE INTO bookings (trip_id, member_id, status, guests, queue_no) VALUES"
        " (?,?,?,?, (SELECT COALESCE(MAX(queue_no), 0) + 1 FROM bookings))",
        (trip_id, member_id, status, json.dumps(list(guests))))


def set_status(conn: sqlite3.Connection, booking: Booking, status: BookingStatus) -> None:
    """Change a booking's status."""
    conn.execute("UPDATE bookings SET status = ? WHERE trip_id = ? AND member_id = ?",
                 (status, booking.trip_id, booking.member_id))


def set_guests(conn: sqlite3.Connection, booking: Booking, guests: Sequence[str]) -> None:
    """Replace a booking's guests."""
    conn.execute("UPDATE bookings SET guests = ? WHERE trip_id = ? AND member_id = ?",
                 (json.dumps(list(guests)), booking.trip_id, booking.member_id))


def trips_to_leave(conn: sqlite3.Connection, member_id: int, now: datetime) -> List[Booking]:
    """The member's live bookings on uncancelled trips that have not started."""
    rows = conn.execute(
        "SELECT b.* FROM bookings b JOIN trips t ON t.id = b.trip_id"
        " WHERE b.member_id = ? AND b.status != ? AND NOT t.cancelled AND t.starts_at > ?",
        (member_id, BookingStatus.OUT, clock.iso(now)))
    return [_to_booking(row) for row in rows]


def awaiting_reminder(conn: sqlite3.Connection, trip: Trip, limit: int) -> List[Entry]:
    """Some of those with a place who have not been reminded about the trip's current time."""
    rows = conn.execute(
        "SELECT b.*, m.* FROM bookings b JOIN members m ON m.id = b.member_id"
        " LEFT JOIN reminders r ON r.trip_id = b.trip_id AND r.member_id = b.member_id"
        " WHERE b.trip_id = ? AND b.status = ? AND m.active AND r.starts_at IS NOT ?"
        " ORDER BY b.queue_no LIMIT ?",
        (trip.id, BookingStatus.GOING, clock.iso(trip.starts_at), limit))
    return [Entry(_to_booking(row), to_member(row)) for row in rows]


def record_reminder(conn: sqlite3.Connection, trip: Trip, member_id: int) -> None:
    """Note a reminder for the trip's current time."""
    conn.execute("INSERT OR REPLACE INTO reminders VALUES (?,?,?)",
                 (trip.id, member_id, clock.iso(trip.starts_at)))


def reminded_time(conn: sqlite3.Connection, trip_id: int, member_id: int) -> Optional[datetime]:
    """The trip time the member was last reminded about, or None."""
    row = conn.execute("SELECT starts_at FROM reminders WHERE trip_id = ? AND member_id = ?",
                       (trip_id, member_id)).fetchone()
    return clock.parse(row["starts_at"]) if row else None


def forget_reminder(conn: sqlite3.Connection, trip_id: int, member_id: int) -> None:
    """Allow the member to be reminded again."""
    conn.execute("DELETE FROM reminders WHERE trip_id = ? AND member_id = ?", (trip_id, member_id))
