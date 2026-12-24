"""What happens at a set time, without anyone asking: reminders, lapsed offers, the late window and
the empty-place alert. Each pass looks at the clock afresh, so a clock that jumps days ahead gets
everything that fell due, once.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from . import notices as tell
from .meal_watch import watch_meals
from .notices import Notice
from .pay_watch import watch_payments
from .places import TripPlaces
from .membership import active_organiser, member_zone
from .records import Member, Trip
from .trip_sheet import sheet_time


def reminder_time(trip: Trip, places: TripPlaces, member: Member | None = None) -> datetime:
    """`reminder_days` before the trip's day, at `reminder_hour`:00, on the member's calendar and clock
    (their own time zone, else the club's)."""
    settings = places.settings
    zone = member_zone(member, settings.zone)
    start_day = trip.starts_at.astimezone(zone).date() - timedelta(days=settings.reminder_days)
    local = datetime(start_day.year, start_day.month, start_day.day, settings.reminder_hour, tzinfo=zone)
    return local.astimezone(trip.starts_at.tzinfo)


def do_what_is_due(places: TripPlaces) -> None:
    for trip in places.record.trips.values():
        watch_payments(trip, places)  # money is still owed once a trip has started or is cancelled
        if not trip.is_open(places.now):
            continue
        places.let_held_offer_lapse(trip)
        places.fill_free_places(trip)
        _send_due_reminders(trip, places)
        _alert_contacts_to_empty_place(trip, places)
        watch_meals(trip, places)
        _send_trip_sheet(trip, places)


def _send_due_reminders(trip: Trip, places: TripPlaces) -> None:
    """One reminder per place-holder per trip; someone given a place later gets it at once."""
    if places.now >= reminder_time(trip, places):
        trip.reminder_round_done = True
    for member_id in _people_to_remind(trip):
        if member_id in trip.reminded:
            continue
        if places.now < reminder_time(trip, places, places.record.member(member_id)):
            continue
        trip.reminder_round_done = True
        trip.reminded.append(member_id)
        places.notices.append(Notice(tell.REMINDER, member_id, trip.id))


def _send_trip_sheet(trip: Trip, places: TripPlaces) -> None:
    """Once per trip, to its contacts; never for a trip created or moved after the sheet's time."""
    hour = places.settings.trip_sheet_hour
    if hour is None or trip.sheet_sent:
        return
    due = sheet_time(trip, hour, places.settings.zone)
    if due is None or places.now < due or (trip.timed_at is not None and trip.timed_at > due):
        return
    # it holds diets and allergies, so it waits for a contact rather than go to a fallback address
    if not any(active_organiser(places.record, member_id) for member_id in trip.contacts):
        return
    trip.sheet_sent = True
    places.notices.append(Notice(tell.TRIP_SHEET, None, trip.id))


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
