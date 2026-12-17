"""What happens at a set time, without anyone asking: reminders, lapsed offers, the late window,
the empty-place alert and allergy warnings. Each pass looks at the clock afresh, so a clock that jumps days ahead gets
everything that fell due, once.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from . import notices as tell
from .notices import Notice
from .food import new_allergy_warnings
from .places import TripPlaces
from .records import Trip


def reminder_time(trip: Trip, places: TripPlaces) -> datetime:
    """`reminder_days` before the trip's day, at `reminder_hour`:00 club time."""
    settings = places.settings
    start_day = trip.starts_at.astimezone(settings.zone).date() - timedelta(days=settings.reminder_days)
    local = datetime(start_day.year, start_day.month, start_day.day, settings.reminder_hour, tzinfo=settings.zone)
    return local.astimezone(trip.starts_at.tzinfo)


def do_what_is_due(places: TripPlaces) -> None:
    for trip in places.record.trips.values():
        if not trip.is_open(places.now):
            continue
        places.let_held_offer_lapse(trip)
        places.fill_free_places(trip)
        _send_due_reminders(trip, places)
        _alert_contacts_to_empty_place(trip, places)
        _warn_contacts_of_allergies(trip, places)


def _send_due_reminders(trip: Trip, places: TripPlaces) -> None:
    """One reminder per place-holder per trip; someone given a place later gets it at once."""
    due = reminder_time(trip, places)
    if places.now < due:
        return
    late_reminders = trip.reminder_round_done
    trip.reminder_round_done = True
    for member_id in _people_to_remind(trip):
        if member_id not in trip.reminded:
            trip.reminded.append(member_id)
            places.notices.append(Notice(tell.REMINDER, member_id, trip.id))


def _people_to_remind(trip: Trip) -> list[int]:
    people = [booking.member_id for booking in trip.going]
    return people


def _warn_contacts_of_allergies(trip: Trip, places: TripPlaces) -> None:
    """Looks at the trip as it stands, so it does not matter what brought a clash about."""
    warnings = new_allergy_warnings(places.record, trip)
    if warnings:
        places.notices.append(Notice(tell.ALLERGY, None, trip.id, {"warnings": "\n".join(warnings)}))


def _alert_contacts_to_empty_place(trip: Trip, places: TripPlaces) -> None:
    """a place still empty with people waiting, close to the start: the contacts are told once."""
    if trip.empty_place_alert_sent:
        return
    alert_from = trip.starts_at - timedelta(hours=places.settings.empty_place_alert_hours)
    if places.now < alert_from or trip.free_places() < 1 or not trip.waiting:
        return
    trip.empty_place_alert_sent = True
    places.notices.append(Notice(tell.EMPTY_PLACE, None, trip.id))
