"""Tells a trip's contacts about an empty place shortly before the start."""

from __future__ import annotations

from . import bookings, limits, notify
from .context import Work
from .models import MailKind


def send_due(work: Work) -> None:
    """For each trip within `empty_place_alert_hours` of starting that has a place
    free, mail its contacts, once for that date. A place that first comes free
    inside those hours is reported then. Raises sqlite3.Error."""
    lead = work.config.empty_place_alert_hours * limits.SECONDS_PER_HOUR
    for trip in work.store.open_trips(work.now):
        if work.now < trip.starts_at - lead or work.store.alerted_empty(trip):
            continue
        free = bookings.free_places(work.store, trip)
        if free <= 0:
            continue
        notify.tell_contacts(work, MailKind.EMPTY_PLACE, trip, {
            "free": str(free), "waiting": str(len(bookings.waiting(work.store, trip.id))),
        })
        work.store.mark_alerted_empty(trip)
