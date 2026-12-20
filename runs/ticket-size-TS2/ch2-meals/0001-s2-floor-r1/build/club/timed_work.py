"""What happens at a set time, without anyone asking: reminders, lapsed offers, the late window and
the empty-place alert, and telling contacts of a new allergy clash. Each pass looks at the clock afresh, so a clock that jumps days ahead gets
everything that fell due, once.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from . import notices as tell
from .food import allergy_clashes, share_out
from .notices import Notice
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
        _alert_contacts_to_allergies(trip, places)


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


def _alert_contacts_to_empty_place(trip: Trip, places: TripPlaces) -> None:
    """a place still empty with people waiting, close to the start: the contacts are told once."""
    if trip.empty_place_alert_sent:
        return
    alert_from = trip.starts_at - timedelta(hours=places.settings.empty_place_alert_hours)
    if places.now < alert_from or trip.free_places() < 1 or not trip.waiting:
        return
    trip.empty_place_alert_sent = True
    places.notices.append(Notice(tell.EMPTY_PLACE, None, trip.id))


def _alert_contacts_to_allergies(trip: Trip, places: TripPlaces) -> None:
    """One mail for the clashes that are new, whatever caused them: a meal, a place or a diet.
    A clash that goes away is forgotten, so it is told again if it comes back."""
    clashes = allergy_clashes(share_out(places.record, trip))
    new = [sentence for key, sentence in clashes.items() if key not in trip.allergy_clashes]
    trip.allergy_clashes = list(clashes)
    if new:
        places.notices.append(Notice(tell.ALLERGY, None, trip.id, {"warnings": "\n".join(new)}))
