"""The club's rules, as pure functions of trips, bookings, the time and the config."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, time, timedelta

from walking.config import Config
from walking.domain import Booking, BookingStatus, Trip


def places_taken(bookings: Sequence[Booking]) -> int:
    """Places held by members who are going, guests included. Cannot fail."""
    return sum(b.places for b in bookings if b.status is BookingStatus.GOING)


def waiting_list(bookings: Sequence[Booking]) -> list[Booking]:
    """Waiting bookings, first in line first. Cannot fail."""
    waiting = [b for b in bookings if b.status is BookingStatus.WAITING]
    return sorted(waiting, key=lambda b: b.queue_no)


def someone_waiting_fits(bookings: Sequence[Booking], free: int) -> bool:
    """Whether anyone waiting could use `free` places. Cannot fail."""
    return any(b.places <= free for b in waiting_list(bookings))


def in_late_window(trip: Trip, now: datetime, config: Config) -> bool:
    """Whether it is too close to the start to move anyone up automatically. Cannot fail."""
    return trip.starts_at - now <= timedelta(hours=config.late_window_hours)


@dataclass(frozen=True)
class Moves:
    """What should happen to a trip's waiting list now."""

    promote: list[Booking]
    offer: list[Booking]
    withdraw: list[Booking]
    """Offers that lapsed, so that the next free place is announced again."""


def waiting_list_moves(
    trip: Trip, bookings: Sequence[Booking], now: datetime, config: Config
) -> Moves:
    """Decide who moves up, and who is offered a place.

    Precondition: `bookings` are all the bookings of `trip`. Cannot fail.
    A booking too big for the free places is passed over and keeps its turn.
    """
    moves = Moves([], [], [])
    if not trip.open(now):
        return moves
    free = trip.places - places_taken(bookings)
    late = in_late_window(trip, now, config)
    for booking in waiting_list(bookings):
        fits = booking.places <= free
        if fits and not late:
            moves.promote.append(booking)
            free -= booking.places
        elif fits and not booking.offered:
            moves.offer.append(booking)
        elif not fits and booking.offered:
            moves.withdraw.append(booking)
    return moves


def reminder_time(trip: Trip, config: Config) -> datetime:
    """When reminders for `trip` fall due: a set hour, club time, some days before.

    Precondition: `trip.starts_at` is timezone-aware and after year 1 by `reminder_days`.
    """
    local_date = trip.starts_at.astimezone(config.timezone).date()
    day = local_date - timedelta(days=config.reminder_days)
    return datetime.combine(day, time(config.reminder_hour), tzinfo=config.timezone)


def reminder_due(trip: Trip, booking: Booking, now: datetime, config: Config) -> bool:
    """Whether this booking should be reminded now. Cannot fail beyond `reminder_time`."""
    return (
        trip.open(now)
        and booking.status is BookingStatus.GOING
        and not booking.reminded
        and now >= reminder_time(trip, config)
    )


def empty_place_alert_due(
    trip: Trip, bookings: Sequence[Booking], now: datetime, config: Config
) -> bool:
    """Whether the trip's contacts should now be told a place is empty. Cannot fail."""
    return (
        trip.open(now)
        and not trip.alerted
        and trip.starts_at - now <= timedelta(hours=config.empty_place_alert_hours)
        and places_taken(bookings) < trip.places
    )


def short_name(full_name: str) -> str:
    """First name and last initial, such as "Mary O.".

    Precondition: `full_name` holds at least one non-space character, else IndexError.
    """
    words = full_name.split()
    if len(words) == 1:
        return words[0]
    return f"{words[0]} {words[-1][0].upper()}."
