"""The club's booking and timing rules. Pure functions: nothing here can fail on I/O."""

from collections.abc import Sequence
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from club.models import Booking, BookingStatus, Trip


def places_taken(bookings: Sequence[Booking]) -> int:
    """Places held by the people going, guests included."""
    return sum(b.size for b in bookings if b.status is BookingStatus.GOING)


def places_free(trip: Trip, bookings: Sequence[Booking]) -> int:
    """Empty places. Negative when an organiser has made the trip over-full."""
    return trip.places - places_taken(bookings)


def waiting_list(bookings: Sequence[Booking]) -> list[Booking]:
    """Waiting bookings, first in line first."""
    return sorted((b for b in bookings if b.status is BookingStatus.WAITING), key=lambda b: b.id)


def has_started(trip: Trip, now: datetime) -> bool:
    return now >= trip.starts_at


def in_late_window(trip: Trip, now: datetime, late_window_hours: int) -> bool:
    """True when the trip is so close that nobody is moved up automatically."""
    return now >= trip.starts_at - timedelta(hours=late_window_hours)


def promotions(bookings: Sequence[Booking], free: int) -> list[Booking]:
    """Who moves up into ``free`` places: in order, passing over any who do not fit."""
    moved: list[Booking] = []
    for booking in waiting_list(bookings):
        if booking.size <= free:
            moved.append(booking)
            free -= booking.size
    return moved


def offer_recipients(bookings: Sequence[Booking], free: int) -> list[Booking]:
    """Everyone waiting who could accept one of the ``free`` places."""
    return [b for b in waiting_list(bookings) if b.size <= free]


def reminder_due_at(starts_at: datetime, zone: ZoneInfo, days_before: int, hour: int) -> datetime:
    """``hour`` o'clock club time, ``days_before`` days before the trip's date."""
    day = starts_at.astimezone(zone).date() - timedelta(days=days_before)
    return datetime.combine(day, time(hour), tzinfo=zone)


def empty_place_alert_due(
    trip: Trip, bookings: Sequence[Booking], now: datetime, alert_hours: int
) -> bool:
    """True, once per trip, when a place is empty close to the start."""
    return (
        not trip.cancelled
        and not trip.empty_place_alerted
        and not has_started(trip, now)
        and now >= trip.starts_at - timedelta(hours=alert_hours)
        and places_free(trip, bookings) > 0
    )


def short_name(name: str) -> str:
    """First name and initial, e.g. ``Mary O.``; a single name is left as it is."""
    parts = name.split()
    if len(parts) < 2:
        return name
    return f"{parts[0]} {parts[-1][0]}."
