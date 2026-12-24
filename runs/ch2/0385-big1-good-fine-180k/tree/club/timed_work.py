"""What happens at a set time, without anyone asking: reminders, lapsed offers, the late window and
the empty-place alert. Each pass looks at the clock afresh, so a clock that jumps days ahead gets
everything that fell due, once.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from . import notices as tell
from .meal_watch import watch_meals
from .notices import Notice
from .places import TripPlaces
from .records import Member, Trip
from .trip_sheet import sheet_is_due, sheet_text
from .zones import zone_of


def reminder_time(trip: Trip, places: TripPlaces, member: Member | None = None) -> datetime:
    """`reminder_days` before the trip's day, at `reminder_hour`:00, on the calendar where the member is
    (their own time zone, else the club's)."""
    settings = places.settings
    zone = zone_of(member, settings.zone)
    start_day = trip.starts_at.astimezone(zone).date() - timedelta(days=settings.reminder_days)
    local = datetime(start_day.year, start_day.month, start_day.day, settings.reminder_hour, tzinfo=zone)
    return local.astimezone(trip.starts_at.tzinfo)


def reminder_at(trip: Trip, places: TripPlaces, member_id: int) -> datetime:
    """When this person's reminder is or was due: what it was when sent, else by their zone now."""
    if member_id in trip.reminder_due:
        return trip.reminder_due[member_id]
    return reminder_time(trip, places, places.record.member(member_id))


def do_what_is_due(places: TripPlaces) -> None:
    for trip in places.record.trips.values():
        _tell_late_payers(trip, places)
        if not trip.is_open(places.now):
            continue
        places.let_held_offer_lapse(trip)
        places.fill_free_places(trip)
        _send_due_reminders(trip, places)
        _alert_contacts_to_empty_place(trip, places)
        _send_trip_sheet(trip, places)
        watch_meals(trip, places)


def _send_due_reminders(trip: Trip, places: TripPlaces) -> None:
    """One reminder per place-holder per trip; someone given a place later gets it at once."""
    for member_id in _people_to_remind(trip):
        if member_id not in trip.reminded:
            due = reminder_time(trip, places, places.record.member(member_id))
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


def _tell_late_payers(trip: Trip, places: TripPlaces) -> None:
    ledger = places.record.ledgers.get(trip.id)
    if ledger is None or ledger.settled is None or not ledger.settled.get("pay_by"):
        return
    from .budget import TripBudget
    from .settling import Rules
    TripBudget(places.record, Rules(), places).tell_late_payers(trip)


def _send_trip_sheet(trip: Trip, places: TripPlaces) -> None:
    """The contacts get the trip sheet once, from the evening before."""
    if not sheet_is_due(trip, places.settings, places.now):
        return
    trip.sheet_sent = True
    text = sheet_text(places.record, trip, places.settings)
    places.notices.append(Notice(tell.TRIP_SHEET, None, trip.id, {"sheet": text}, to_contacts=True))
