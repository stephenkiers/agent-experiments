"""One reminder per member per trip date, at reminder_hour club time."""
from datetime import datetime, time, timedelta

from .limits import TRIPS_PAGE
from .models import BookingStatus, MailKind, MailState, Trip
from .notify import email_member_about_trip
from .unit import Unit


def reminder_due_at(unit: Unit, trip: Trip) -> datetime:
    """reminder_hour, reminder_days before the trip's date in the club's time zone."""
    zone = unit.settings.zone
    day = trip.starts_at.astimezone(zone).date() - timedelta(days=unit.settings.reminder_days)
    return datetime.combine(day, time(unit.settings.reminder_hour), tzinfo=zone)


def queue_due_reminders(unit: Unit) -> None:
    """Safe to call as often as you like. Trips that have started are never reminded."""
    for trip in unit.repo.upcoming_trips(unit.now, TRIPS_PAGE):
        if trip.cancelled or unit.now < reminder_due_at(unit, trip):
            continue
        for seat in unit.repo.seats(trip.id, BookingStatus.GOING):
            if unit.repo.claim_reminder(trip.id, seat.member.id):
                email_member_about_trip(unit, MailKind.REMINDER, seat.member.id, trip)


def withdraw_unsent_reminder(unit: Unit, trip_id: int, member_id: int) -> None:
    """After a drop-out: a reminder still unsent is forgotten, so rejoining gets one."""
    for mail in unit.repo.pending_mail(MailKind.REMINDER, trip_id):
        if mail.member_id == member_id:
            unit.repo.close_mail(mail.id, MailState.DROPPED)
            unit.repo.clear_reminder(trip_id, member_id)


def start_reminders_again(unit: Unit, trip_id: int) -> None:
    """After a change of date or time: withdraw unsent reminders and forget sent ones."""
    for mail in unit.repo.pending_mail(MailKind.REMINDER, trip_id):
        unit.repo.close_mail(mail.id, MailState.DROPPED)
    unit.repo.clear_reminders(trip_id)
