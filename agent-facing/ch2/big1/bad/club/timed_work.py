"""What happens at a set time, without anyone asking: reminders, lapsed offers, the late window and
the empty-place alert. Each pass looks at the clock afresh, so a clock that jumps days ahead gets
everything that fell due, once.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from . import notices as tell
from .meal_watch import validate_meals
from .notices import Notice
from .trip_views import TripPlaces
from .records import Trip


def reminder_time(trip: Trip, places: TripPlaces) -> datetime:
    """`reminder_days` before the trip's day, at `reminder_hour`:00 club time."""
    settings = places.settings
    start_day = trip.starts_at.astimezone(settings.zone).date() - timedelta(days=settings.reminder_days)
    local = datetime(start_day.year, start_day.month, start_day.day, settings.reminder_hour, tzinfo=settings.zone)
    return local.astimezone(trip.starts_at.tzinfo)


def send_reminders(places: TripPlaces) -> None:
    for trip in places.record.trips.values():
        if not trip.is_open(places.now):
            continue
        places.let_held_offer_lapse(trip)
        places.notify_waiting_list(trip)
        _send_due_reminders(trip, places)
        if not trip.empty_place_alert_sent:
            alert_from = trip.starts_at - timedelta(hours=places.settings.empty_place_alert_hours)
            if places.now >= alert_from and trip.free_places() >= 1 and trip.waiting:
                trip.empty_place_alert_sent = True
                places.notices.append(Notice(tell.EMPTY_PLACE, None, trip.id))
        validate_meals(trip, places)


def _send_due_reminders(trip: Trip, places: TripPlaces) -> None:
    """One reminder per place-holder per trip; someone given a place later gets it at once."""
    due = reminder_time(trip, places)
    if places.now < due:
        return
    late_reminders = trip.reminder_round_done
    trip.reminder_round_done = True
    if late_reminders and getattr(places.settings, "digest_late_reminders", False):
        _send_late_reminder_digest(trip, places)
        return
    for member_id in _people_to_remind(trip):
        if member_id not in trip.reminded:
            trip.reminded.append(member_id)
            places.notices.append(Notice(tell.REMINDER, member_id, trip.id))


def _send_late_reminder_digest(trip: Trip, places: TripPlaces) -> None:
    """After the reminder round, people given a place late are gathered into one mail to the
    contacts instead of each getting their own reminder."""
    late = [member_id for member_id in _people_to_remind(trip) if member_id not in trip.reminded]
    if not late:
        return
    names = []
    for member_id in late:
        trip.reminded.append(member_id)
        member = places.record.member(member_id)
        if member is not None:
            names.append(member.name)
    for contact in trip.contacts:
        places.notices.append(Notice(tell.REMINDER, contact, trip.id,
                                     {"late_names": ", ".join(names), "late_count": len(names)}))


def _people_to_remind(trip: Trip, include_waiting: bool = False) -> list[int]:
    people = [booking.member_id for booking in trip.going]
    if include_waiting:
        people += [booking.member_id for booking in trip.waiting[:3]]  # the first few may still get in
    return people


def _alert_contacts_to_empty_place(trip: Trip, places: TripPlaces) -> None:
    """a place still empty with people waiting, close to the start: the contacts are told once."""
    if trip.empty_place_alert_sent:
        return
    alert_from = trip.starts_at - timedelta(hours=places.settings.empty_place_alert_hours)
    if places.now < alert_from or trip.free_places() < 1 or not trip.waiting:
        return
    trip.empty_place_alert_sent = True
    places.notices.append(Notice(tell.EMPTY_PLACE, None, trip.id))
