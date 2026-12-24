"""What happens at a set time, without anyone asking: reminders, lapsed offers, the late window and
the empty-place alert. Each pass looks at the clock afresh, so a clock that jumps days ahead gets
everything that fell due, once.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from . import notices as tell
from .budget import TripBudget
from .meal_watch import watch_meals
from .settling import Rules
from .trip_sheet import sheet_time
from .notices import Notice
from .places import TripPlaces
from .records import Member, Trip
from .zones import local_date, zone_of


def reminder_time(trip: Trip, places: TripPlaces, member: Member | None = None) -> datetime:
    """`reminder_days` before the trip's day, at `reminder_hour`:00, where the member is (or in the
    club's zone for someone with no zone of their own)."""
    settings = places.settings
    zone = zone_of(member, settings)
    start_day = local_date(trip.starts_at, zone) - timedelta(days=settings.reminder_days)
    local = datetime(start_day.year, start_day.month, start_day.day, settings.reminder_hour, tzinfo=zone)
    return local.astimezone(trip.starts_at.tzinfo)


def do_what_is_due(places: TripPlaces) -> None:
    for trip in places.record.trips.values():
        if trip.id in places.record.ledgers:
            TripBudget(places.record, Rules(), places).chase_late_payments(trip)
    for trip in places.record.trips.values():
        if not trip.is_open(places.now):
            continue
        places.let_held_offer_lapse(trip)
        places.fill_free_places(trip)
        _send_due_reminders(trip, places)
        _alert_contacts_to_empty_place(trip, places)
        _send_trip_sheet(trip, places)
        watch_meals(trip, places)


def _send_due_reminders(trip: Trip, places: TripPlaces) -> None:
    """One reminder per place-holder per trip, at their own reminder time; someone given a place
    later gets it at once."""
    if places.now >= reminder_time(trip, places):
        trip.reminder_round_done = True
    for member_id in _people_to_remind(trip):
        if member_id in trip.reminded:
            continue
        if places.now >= reminder_time(trip, places, places.record.member(member_id)):
            trip.reminded.append(member_id)
            places.notices.append(Notice(tell.REMINDER, member_id, trip.id))


def _send_trip_sheet(trip: Trip, places: TripPlaces) -> None:
    """The evening before, the contacts get the sheet, once."""
    when = sheet_time(trip, places.settings)
    if when is None or trip.sheet_sent or places.now < when:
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
