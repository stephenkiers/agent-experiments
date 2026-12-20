"""What happens at a set time, without anyone asking: reminders, lapsed offers, the late window and
the empty-place alert, the trip sheet, and late payments. Each pass looks at the clock afresh, so a clock that jumps days ahead gets
everything that fell due, once.
"""

from __future__ import annotations

from datetime import datetime, timedelta, tzinfo

from . import notices as tell
from .meal_watch import watch_meals
from .notices import Notice
from .pay_watch import watch_payments
from .places import TripPlaces
from .records import Trip
from .settings import ClubSettings
from .trip_sheet import sheet_is_due
from .zones import member_zone


def reminder_time(trip: Trip, settings: ClubSettings, zone: tzinfo) -> datetime:
    """`reminder_days` before the trip's date in `zone`, at `reminder_hour`:00 there."""
    start_day = trip.starts_at.astimezone(zone).date() - timedelta(days=settings.reminder_days)
    local = datetime(start_day.year, start_day.month, start_day.day, settings.reminder_hour, tzinfo=zone)
    return local.astimezone(trip.starts_at.tzinfo)


def do_what_is_due(places: TripPlaces) -> None:
    for trip in places.record.trips.values():
        watch_payments(trip, places)  # money is still owed after the trip has started
        if not trip.is_open(places.now):
            continue
        places.let_held_offer_lapse(trip)
        places.fill_free_places(trip)
        _send_due_reminders(trip, places)
        _alert_contacts_to_empty_place(trip, places)
        watch_meals(trip, places)
        _send_due_sheet(trip, places)


def _send_due_sheet(trip: Trip, places: TripPlaces) -> None:
    if sheet_is_due(trip, places.settings, places.now):
        trip.sheet_sent = True
        places.notices.append(Notice(tell.TRIP_SHEET, None, trip.id))


def _send_due_reminders(trip: Trip, places: TripPlaces) -> None:
    """One reminder per place-holder per trip; someone given a place later gets it at once."""
    for member_id in _people_to_remind(trip):
        if member_id in trip.reminded:
            continue
        zone = member_zone(places.record.member(member_id), places.settings)
        due = reminder_time(trip, places.settings, zone)
        if places.now < due:
            continue
        trip.reminder_due[member_id] = due
        trip.reminder_round_done = True
        trip.reminded.append(member_id)
        places.notices.append(Notice(tell.REMINDER, member_id, trip.id))


def _people_to_remind(trip: Trip) -> list[int]:
    people = [booking.member_id for booking in trip.going]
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
