"""Work that happens because the time has come: reminders and empty-place alerts."""

from dataclasses import replace

from club import messages, rules
from club.action import Action
from club.models import BookingStatus, Trip


def run_due(action: Action) -> None:
    """Queue everything now due. Safe to repeat: each item is recorded as done.

    Raises sqlite3.Error if storage fails.
    """
    action.tx.purge_expired_credentials(action.now)
    for trip in action.tx.upcoming_trips(action.now):
        if not trip.cancelled:
            _send_reminders(action, trip)
            _send_empty_place_alert(action, trip)


def _send_reminders(action: Action, trip: Trip) -> None:
    config = action.config
    due = rules.reminder_due_at(
        trip.starts_at, config.timezone, config.reminder_days, config.reminder_hour
    )
    if action.now < due:
        return
    for booking in action.tx.bookings(trip.id):
        if booking.status is BookingStatus.GOING and not action.tx.was_reminded(
            trip.id, booking.member_id
        ):
            member = action.member(booking.member_id)
            action.tx.queue_mail(messages.reminder(member, trip, config.timezone))
            action.tx.mark_reminded(trip.id, booking.member_id)


def _send_empty_place_alert(action: Action, trip: Trip) -> None:
    all_bookings = action.tx.bookings(trip.id)
    if not rules.empty_place_alert_due(
        trip, all_bookings, action.now, action.config.empty_place_alert_hours
    ):
        return
    recipients = [m.email for m in action.tx.contacts(trip.id)]
    for address in recipients or [action.config.club_contact]:
        action.tx.queue_mail(
            messages.empty_place(
                address,
                trip,
                rules.places_free(trip, all_bookings),
                len(rules.waiting_list(all_bookings)),
                action.config.timezone,
            )
        )
    action.tx.save_trip(replace(trip, empty_place_alerted=True))
