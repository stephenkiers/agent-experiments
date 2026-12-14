"""The rules about places, as pure functions of the facts. Nothing here reads or writes.

* A booking is one member plus any guests, and they are never split up.
* A freed place goes to the first waiting booking that fits. One that is too big is passed
  over but stays where it is in the queue.
* In the late window before a trip nothing moves by itself: those who would fit are
  emailed, and the first to accept gets the place.
"""

from __future__ import annotations

import datetime as dt
import zoneinfo
from collections.abc import Sequence

from .errors import Refused
from .models import Booking, BookingStatus


def free_places(places: int, going: Sequence[Booking]) -> int:
    """Negative when a trip is over-full."""
    return places - sum(booking.size for booking in going)


def in_late_window(now: dt.datetime, starts_at: dt.datetime, window_hours: int) -> bool:
    """Whether `now` is within `window_hours` of the start, or later."""
    return now >= starts_at - dt.timedelta(hours=window_hours)


def reserved_for_waiting(late: bool, free: int, waiting: Sequence[Booking],
                         member_id: int) -> bool:
    """Late on, a free place that someone else waiting could use is theirs to accept first."""
    return late and any(
        booking.size <= free and booking.member.id != member_id for booking in waiting)


def new_booking_status(size: int, free: int, reserved: bool,
                       over_limit: bool) -> BookingStatus:
    """Where a new booking of `size` people goes. Never fails."""
    if over_limit or (size <= free and not reserved):
        return BookingStatus.GOING
    return BookingStatus.WAITING


def check_guest_addition(booking: Booking, max_guests: int, free: int, reserved: bool,
                         over_limit: bool) -> None:
    """Raises Refused if this booking may not take one more guest."""
    if len(booking.guests) >= max_guests:
        raise Refused(f"You can bring at most {max_guests} guest(s) on a trip.")
    no_room = free < 1 or (booking.status is BookingStatus.GOING and reserved)
    if no_room and not over_limit:
        raise Refused("There is no room for a guest. Your booking has not changed.")


def promotions(free: int, waiting: Sequence[Booking]) -> list[Booking]:
    """Who moves up, given the queue in order."""
    chosen = []
    for booking in waiting:
        if booking.size <= free:
            free -= booking.size
            chosen.append(booking)
    return chosen


def who_fits(free: int, waiting: Sequence[Booking]) -> list[Booking]:
    """Who could take a free place by accepting it."""
    return [booking for booking in waiting if booking.size <= free]


def reminder_due_at(starts_at: dt.datetime, zone: zoneinfo.ZoneInfo, days: int,
                    hour: int) -> dt.datetime:
    """`hour` o'clock in `zone`, `days` calendar days before the start."""
    day = starts_at.astimezone(zone).date() - dt.timedelta(days=days)
    return dt.datetime.combine(day, dt.time(hour), zone)


def short_name(name: str) -> str:
    """'Mary O.' from 'Mary O'Brien'."""
    parts = name.split()
    return f"{parts[0]} {parts[-1][0].upper()}." if len(parts) > 1 else name
