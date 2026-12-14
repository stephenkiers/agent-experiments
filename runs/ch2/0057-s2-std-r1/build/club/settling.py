"""What happens to the waiting list after anything changes on a trip."""

from dataclasses import dataclass
from datetime import datetime

from club import rules
from club.context import Context
from club.models import Trip
from club.store import Records


@dataclass(frozen=True)
class Snapshot:
    """A trip's free places, and who could take one, before a change."""

    free: int
    fitting_ids: frozenset[int]


def snapshot(records: Records, trip: Trip) -> Snapshot:
    bookings = records.bookings(trip.id)
    return Snapshot(
        rules.free_places(trip, bookings),
        frozenset(booking.id for booking in rules.fitting(trip, bookings)),
    )


def settle(context: Context, records: Records, trip: Trip, before: Snapshot, now: datetime) -> None:
    """Fill or offer free places. ``trip`` must be upcoming and not cancelled.

    Before the late window, waiting bookings are moved up in order; one too big for
    what is free keeps its turn while smaller ones behind it go. In the late window
    nobody is moved: those who could accept are emailed, everyone if more places
    have come free, otherwise only those who could not accept before.

    Raises sqlite3.Error.
    """
    if not rules.in_late_window(trip, now, context.config.late_window_hours):
        while candidates := rules.fitting(trip, records.bookings(trip.id)):
            records.set_going(candidates[0].id)
            records.queue_email(context.writer.promoted(trip, candidates[0]))
        return
    bookings = records.bookings(trip.id)
    more_free = rules.free_places(trip, bookings) > before.free
    for booking in rules.fitting(trip, bookings):
        if more_free or booking.id not in before.fitting_ids:
            records.queue_email(context.writer.offer(trip, booking))
