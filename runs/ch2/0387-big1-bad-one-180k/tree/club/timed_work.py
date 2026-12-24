"""What happens at a set time, without anyone asking: reminders, lapsed offers, the late window and
the empty-place alert. Each pass looks at the clock afresh, so a clock that jumps days ahead gets
everything that fell due, once.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from . import notices as tell
from .meal_watch import validate_meals
from .notices import Notice
from .trip_views import TripPlaces
from .records import Trip
from .trip_sheet import send_trip_sheets
from .zones import local_date, reminder_moment


def reminder_time(trip: Trip, places: TripPlaces, member=None) -> datetime:
    """`reminder_days` before the trip's day, at `reminder_hour`:00 where the member is (the club's
    zone for a member with none of their own)."""
    return reminder_moment(trip.starts_at, member, places.settings).astimezone(trip.starts_at.tzinfo)


def send_reminders(places: TripPlaces) -> None:
    _send_pay_late_mails(places)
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
    """One reminder per place-holder per trip, when it is due where they are; someone given a place
    after that time gets it at once. Nobody is reminded twice, whatever their zone becomes."""
    if places.now >= reminder_time(trip, places):
        trip.reminder_round_done = True
    for member_id in _people_to_remind(trip):
        if member_id in trip.reminded:
            continue
        if places.now >= reminder_time(trip, places, places.record.member(member_id)):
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


def _send_pay_late_mails(places: TripPlaces) -> None:
    """Once a pay-by date is over where the payer is, a payment not marked paid is chased: the payer
    gets one mail and the trip's contacts one about them. Each is sent once per settlement."""
    for trip_id, ledger in places.record.ledgers.items():
        figures = ledger.settled
        trip = places.record.trips.get(trip_id)
        if not figures or not figures.get("pay_by") or trip is None:
            continue
        pay_by = date.fromisoformat(figures["pay_by"])
        told = figures.setdefault("late_told", [])
        late: dict[int, list[dict]] = {}
        for payment in figures["payments"]:
            if not payment.get("paid") and payment["from"] not in told:
                late.setdefault(payment["from"], []).append(payment)
        for member_id, payments in late.items():
            member = places.record.member(member_id)
            if member is None or local_date(places.now, member, places.settings) <= pay_by:
                continue
            told.append(member_id)
            pence = sum(p["amount_pence"] for p in payments)
            details = {"amount": _money(pence, places.settings.currency_symbol),
                       "payee": " and ".join(dict.fromkeys(p["to_name"] for p in payments)),
                       "pay_by": figures["pay_by"]}
            places.notices.append(Notice(tell.PAY_LATE, member_id, trip_id, dict(details)))
            places.notices.append(Notice(tell.PAY_LATE_CONTACTS, None, trip_id,
                                         {**details, "member_name": member.name}))


def _money(pence: int, symbol: str) -> str:
    return ("-" if pence < 0 else "") + symbol + str(abs(pence) // 100) + "." + str(abs(pence) % 100).zfill(2)
