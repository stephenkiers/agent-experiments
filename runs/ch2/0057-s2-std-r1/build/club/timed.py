"""Work that happens when the clock reaches a time: reminders and empty-place alerts."""

from dataclasses import replace
from datetime import datetime, timedelta

from club import rules
from club.context import Context
from club.models import BookingStatus, Trip
from club.store import Records


def run(context: Context) -> None:
    """Send everything now due. Each item is sent once, however often this runs.

    Also retries email still queued. Fails as ``Context.work`` does.
    """
    with context.work() as (records, now):
        for trip in records.upcoming_trips(now):
            _remind(context, records, trip, now)
            _alert_empty_places(context, records, trip, now)


def _remind(context: Context, records: Records, trip: Trip, now: datetime) -> None:
    config = context.config
    due = rules.reminder_time(
        trip.starts_at, config.reminder_days, config.reminder_hour, config.timezone
    )
    if now < due:
        return
    for booking in records.bookings(trip.id):
        going = booking.status is BookingStatus.GOING
        if going and not records.reminded(trip.id, booking.member.id):
            records.mark_reminded(trip.id, booking.member.id)
            records.queue_email(context.writer.reminder(trip, booking))


def _alert_empty_places(context: Context, records: Records, trip: Trip, now: datetime) -> None:
    due = trip.starts_at - timedelta(hours=context.config.empty_place_alert_hours)
    if trip.empty_alert_sent or now < due:
        return
    bookings = records.bookings(trip.id)
    free = rules.free_places(trip, bookings)
    if free <= 0:
        return
    addresses = [member.email for member in records.contacts(trip.id)]
    for address in addresses or [context.config.club_contact]:
        email = context.writer.empty_place(trip, address, free, len(rules.waiting(bookings)))
        records.queue_email(email)
    records.update_trip(replace(trip, empty_alert_sent=True))
