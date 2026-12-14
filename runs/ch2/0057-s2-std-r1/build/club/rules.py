"""The club's booking and timing rules. Pure functions: no storage, no transport."""

from collections.abc import Sequence
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from club.models import Booking, BookingStatus, Trip


def places_taken(bookings: Sequence[Booking]) -> int:
    return sum(booking.size for booking in bookings if booking.status is BookingStatus.GOING)


def free_places(trip: Trip, bookings: Sequence[Booking]) -> int:
    """Negative when an organiser has cut places below the number already going."""
    return trip.places - places_taken(bookings)


def waiting(bookings: Sequence[Booking]) -> list[Booking]:
    """The waiting list in order. ``bookings`` must be in the order they were made."""
    return [booking for booking in bookings if booking.status is BookingStatus.WAITING]


def fitting(trip: Trip, bookings: Sequence[Booking]) -> list[Booking]:
    """Waiting bookings for which there are enough free places right now."""
    free = free_places(trip, bookings)
    return [booking for booking in waiting(bookings) if booking.size <= free]


def may_take(trip: Trip, bookings: Sequence[Booking], places: int) -> bool:
    """Whether places can be taken directly, without going past anyone who is waiting."""
    return places <= free_places(trip, bookings) and not fitting(trip, bookings)


def has_started(trip: Trip, now: datetime) -> bool:
    return now >= trip.starts_at


def in_late_window(trip: Trip, now: datetime, late_window_hours: int) -> bool:
    """In the late window nobody is moved up automatically."""
    return now >= trip.starts_at - timedelta(hours=late_window_hours)


def reminder_time(starts_at: datetime, days: int, hour: int, zone: ZoneInfo) -> datetime:
    """``hour``:00 club time, ``days`` calendar days before the trip's club-time date."""
    day = starts_at.astimezone(zone).date() - timedelta(days=days)
    return datetime.combine(day, time(hour), tzinfo=zone)


def short_name(name: str) -> str:
    """First name and last initial ("Mary O."), for showing to other members."""
    parts = name.split()
    return parts[0] if len(parts) == 1 else f"{parts[0]} {parts[-1][0].upper()}."
