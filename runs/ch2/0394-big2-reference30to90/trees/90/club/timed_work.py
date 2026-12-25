"""What happens at a set time, without anyone asking: reminders, lapsed offers, the late window,
the empty-place alert and the trip sheet. Each pass looks at the clock afresh, so a clock that jumps days ahead gets
everything that fell due, once.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from . import notices as tell
from .clock import member_zone
from .budget_watch import watch_budgets
from .deposit_watch import watch_deposits
from .meal_watch import watch_meals
from .notices import Notice
from .opening import watch_openings
from .headcount import watch_headcount
from .joining_note import joining_note_time
from .missing import send_due as send_missing_mails
from .pay_watch import chase_late_payments
from .kit import send_kit_late_mails
from .leaders import send_leader_thanks
from .places import TripPlaces
from .records import Trip
from .trip_sheet import sheet_due


def reminder_time(trip: Trip, places: TripPlaces, member_id: int) -> datetime:
    """`reminder_days` before the trip's day, at `reminder_hour`:00, both where the member is."""
    settings = places.settings
    member = places.record.member(member_id)
    zone = member_zone(member.timezone if member else None, settings.zone)
    try:
        start_day = trip.starts_at.astimezone(trip.date_zone(zone)).date() - timedelta(days=settings.reminder_days)
        local = datetime(start_day.year, start_day.month, start_day.day, settings.reminder_hour, tzinfo=zone)
        return local.astimezone(trip.starts_at.tzinfo)
    except OverflowError:  # a trip dated at the very edge of the calendar
        return trip.starts_at


def reminder_at(trip: Trip, places: TripPlaces, member_id: int) -> datetime:
    """When this member's reminder was due if it has gone, otherwise when it will be."""
    return trip.reminded_due.get(member_id) or reminder_time(trip, places, member_id)


def do_what_is_due(places: TripPlaces) -> None:
    for trip in places.record.trips.values():
        places.settle_kept(trip)  # what was kept for those who dropped out: given back or freed
    watch_budgets(places)  # started and cancelled trips too
    chase_late_payments(places)  # trips long started, so not in the loop below
    send_kit_late_mails(places)  # likewise
    send_leader_thanks(places)  # likewise
    for trip in places.record.trips.values():
        if not trip.is_open(places.now):
            continue
        places.let_held_offer_lapse(trip)
        places.fill_free_places(trip)
        watch_headcount(trip, places)
        if trip.cancelled:
            continue
        _send_due_reminders(trip, places)
        _send_joining_notes(trip, places)
        send_missing_mails(trip, places.record, places.settings, places.now, places.notices)
        _alert_contacts_to_empty_place(trip, places)
        watch_meals(trip, places)
        watch_deposits(trip, places)
        watch_openings(trip, places)
        _send_trip_sheet(trip, places)


def _send_trip_sheet(trip: Trip, places: TripPlaces) -> None:
    """Once per trip, to its contacts; the post writes it after rooms are settled."""
    if trip.trip_sheet_sent:
        return
    due = sheet_due(trip, places.settings)
    if due is not None and places.now >= due:
        trip.trip_sheet_sent = True
        places.notices.append(Notice(tell.TRIP_SHEET, trip_id=trip.id, to_contacts=True))


def _send_due_reminders(trip: Trip, places: TripPlaces) -> None:
    """One reminder per place-holder per trip; someone given a place later gets it at once."""
    for member_id in _people_to_remind(trip):
        if member_id in trip.reminded:
            continue
        due = reminder_time(trip, places, member_id)
        if places.now >= due:
            trip.reminded_due[member_id] = due
            trip.reminder_round_done = True
            trip.reminded.append(member_id)
            places.notices.append(Notice(tell.REMINDER, member_id, trip.id))


def _send_joining_notes(trip: Trip, places: TripPlaces) -> None:
    """One joining note per place-holder per trip, and never a second, whatever moves."""
    for member_id in _people_to_remind(trip):
        if member_id in trip.joining_noted:
            continue
        due = joining_note_time(trip, places.record, places.settings, member_id)
        if due is not None and places.now >= due:
            trip.joining_noted.append(member_id)
            places.notices.append(Notice(tell.JOINING_NOTE, member_id, trip.id))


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
    places.notices.append(Notice(tell.EMPTY_PLACE, trip_id=trip.id, to_contacts=True))
