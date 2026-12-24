"""What happens at a set time, without anyone asking: reminders, lapsed offers, the late window and
the empty-place alert. Each pass looks at the clock afresh, so a clock that jumps days ahead gets
everything that fell due, once.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from . import notices as tell
from .budget import TripBudget
from .trip_sheet import send_due_sheet
from .meal_watch import watch_meals
from .notices import Notice
from .places import TripPlaces
from .dates import local_date, zone_for
from .records import Member, Trip


def reminder_time(trip: Trip, places: TripPlaces, member: Member | None = None) -> datetime:
    """`reminder_days` before the trip's day, at `reminder_hour`:00 where the member is (club time
    for a member with no time zone of their own)."""
    settings = places.settings
    zone = zone_for(member, settings)
    start_day = local_date(trip.starts_at, member, settings) - timedelta(days=settings.reminder_days)
    local = datetime(start_day.year, start_day.month, start_day.day, settings.reminder_hour, tzinfo=zone)
    return local.astimezone(trip.starts_at.tzinfo)


def do_what_is_due(places: TripPlaces) -> None:
    for trip in places.record.trips.values():
        if trip.id in places.record.ledgers:
            TripBudget(places.record, None, places).chase_late_payments(trip)
    for trip in places.record.trips.values():
        if not trip.is_open(places.now):
            continue
        places.let_held_offer_lapse(trip)
        places.fill_free_places(trip)
        _send_due_reminders(trip, places)
        _alert_contacts_to_empty_place(trip, places)
        watch_meals(trip, places)
        send_due_sheet(trip, places)


def _send_due_reminders(trip: Trip, places: TripPlaces) -> None:
    """One reminder per place-holder per trip; someone given a place later gets it at once."""
    for member_id in _people_to_remind(trip):
        if member_id in trip.reminded:
            continue
        if places.now < reminder_time(trip, places, places.record.member(member_id)):
            continue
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
