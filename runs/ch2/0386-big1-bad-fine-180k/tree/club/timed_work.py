"""What happens at a set time, without anyone asking: reminders, lapsed offers, the late window and
the empty-place alert. Each pass looks at the clock afresh, so a clock that jumps days ahead gets
everything that fell due, once.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from . import notices as tell
from .meal_watch import validate_meals
from .notices import Notice
from .trip_views import TripPlaces
from .trip_sheet import send_trip_sheets
from .records import Trip, end_of_date, member_zone


def reminder_time(trip: Trip, places: TripPlaces, member=None) -> datetime:
    """`reminder_days` before the trip's day, at `reminder_hour`:00, on the calendar and clock where
    the member is (their own time zone, else the club's)."""
    settings = places.settings
    zone = member_zone(member, settings.zone)
    start_day = trip.starts_at.astimezone(zone).date() - timedelta(days=settings.reminder_days)
    local = datetime(start_day.year, start_day.month, start_day.day, settings.reminder_hour, tzinfo=zone)
    return local.astimezone(trip.starts_at.tzinfo)


def send_pay_late(places: TripPlaces) -> None:
    """Once per settlement and member: when their pay-by date is over (the calendar where they are,
    to midnight at its end) and a payment of theirs is not marked paid, they and the trip's contacts
    are told."""
    for trip_id, ledger in places.record.ledgers.items():
        figures = ledger.settled
        trip = places.record.trips.get(trip_id)
        if figures is None or trip is None or not figures.get("pay_by"):
            continue
        day = date.fromisoformat(figures["pay_by"])
        told = figures.setdefault("late_told", [])
        owed: dict[int, list[dict]] = {}
        for payment in figures["payments"]:
            if not payment.get("paid") and payment["from"] not in told:
                owed.setdefault(payment["from"], []).append(payment)
        for member_id, payments in owed.items():
            member = places.record.member(member_id)
            if places.now < end_of_date(day, member, places.settings.zone):
                continue
            told.append(member_id)
            text = "; ".join(f"{p['amount']} to {p['to_name']}" for p in payments)
            details = {"owed": text, "person": payments[0]["from_name"]}
            places.notices.append(Notice(tell.PAY_LATE, member_id, trip.id, dict(details)))
            places.notices.append(Notice(tell.PAY_LATE_CONTACTS, None, trip.id, dict(details),
                                         to_contacts=True))


def send_reminders(places: TripPlaces) -> None:
    send_pay_late(places)
    send_trip_sheets(places)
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
    """One reminder per place-holder per trip, each when it is the reminder time where they are;
    someone given a place later gets it at once."""
    def due_for(member_id: int) -> bool:
        return places.now >= reminder_time(trip, places, places.record.member(member_id))

    going = _people_to_remind(trip)
    if not any(due_for(member_id) for member_id in going) and not (
            not going and places.now >= reminder_time(trip, places)):
        return
    late_reminders = trip.reminder_round_done
    if all(due_for(member_id) for member_id in going):
        trip.reminder_round_done = True
    if late_reminders and getattr(places.settings, "digest_late_reminders", False):
        _send_late_reminder_digest(trip, places)
        return
    for member_id in going:
        if member_id not in trip.reminded and due_for(member_id):
            _mark_reminded(trip, places, member_id)
            places.notices.append(Notice(tell.REMINDER, member_id, trip.id))


def _mark_reminded(trip: Trip, places: TripPlaces, member_id: int) -> None:
    """Remember that they were reminded, and when it was due for them then (a later change of
    time zone does not move it)."""
    trip.reminded.append(member_id)
    due = reminder_time(trip, places, places.record.member(member_id))
    trip.reminder_due[member_id] = due.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def reminder_due_text(trip: Trip, places: TripPlaces, member_id: int) -> str:
    """When this person's reminder is or was due, in UTC."""
    if member_id in trip.reminded and member_id in trip.reminder_due:
        return trip.reminder_due[member_id]
    due = reminder_time(trip, places, places.record.member(member_id))
    return due.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _send_late_reminder_digest(trip: Trip, places: TripPlaces) -> None:
    """After the reminder round, people given a place late are gathered into one mail to the
    contacts instead of each getting their own reminder."""
    late = [member_id for member_id in _people_to_remind(trip) if member_id not in trip.reminded
            and places.now >= reminder_time(trip, places, places.record.member(member_id))]
    if not late:
        return
    names = []
    for member_id in late:
        _mark_reminded(trip, places, member_id)
        member = places.record.member(member_id)
        if member is not None:
            names.append(member.name)
    places.notices.append(Notice(tell.REMINDER, None, trip.id,
                                 {"late_names": ", ".join(names), "late_count": len(names)}, to_contacts=True))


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
