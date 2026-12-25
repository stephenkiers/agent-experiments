"""What happens at a set time, without anyone asking: reminders, lapsed offers, the late window and
the empty-place alert. Each pass looks at the clock afresh, so a clock that jumps days ahead gets
everything that fell due, once.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta

from . import notices as tell
from .clock import member_zone, trip_date_in
from .enough import decide_if_short
from .board import end_requests_without_booking
from .joining_note import send_joining_notes
from .missing import send_due as send_missing
from .deposit_watch import chase_late_deposits
from .duties import free_people_not_going as free_duties
from .cars import free_cars_of_people_not_going
from .gifts import end_dead_offers
from .kit_back import send_late as send_kit_late
from .leaders import send_thanks as send_leader_thanks
from .kit_desk import free_what_is_not_wanted
from .questions import drop_answers_of_people_not_booked
from .meal_watch import watch_meals
from .budget import allowed_pence, left_of
from .money import show_amount
from .notices import Notice
from .places import TripPlaces
from .records import Trip
from .trip_sheet import sheet_text, sheet_time


def reminder_time(trip: Trip, places: TripPlaces, member=None) -> datetime:
    """`reminder_days` before the trip's day, at `reminder_hour`:00 where the member is (the club's
    time zone for a member with none of their own)."""
    settings = places.settings
    zone = member_zone(member, settings.zone)
    start_day = trip_date_in(trip, zone) - timedelta(days=settings.reminder_days)
    local = datetime(start_day.year, start_day.month, start_day.day, settings.reminder_hour, tzinfo=zone)
    return local.astimezone(trip.starts_at.tzinfo)


def end_kept(places: TripPlaces) -> None:
    """What was kept for somebody who dropped out: it goes back to them if they are going again, and is
    free when the time is over, or at once if they have left the club or the trip is cancelled."""
    for trip in places.record.trips.values():
        for member_id, until in list(trip.kept.items()):
            member = places.record.member(member_id)
            if (trip.is_going(member_id) or trip.cancelled or member is None or not member.active
                    or places.now >= until):
                del trip.kept[member_id]


def do_what_is_due(places: TripPlaces) -> None:
    end_kept(places)
    free_what_is_not_wanted(places.record, places.now)
    free_cars_of_people_not_going(places)
    drop_answers_of_people_not_booked(places.record)
    free_duties(places.record)
    end_requests_without_booking(places.record)
    end_dead_offers(places)
    for trip in places.record.trips.values():
        if not trip.is_open(places.now):
            continue
        places.let_held_offer_lapse(trip)
        places.fill_free_places(trip)
        _send_due_reminders(trip, places)
        _alert_contacts_to_empty_place(trip, places)
        watch_meals(trip, places)
        _send_trip_sheet(trip, places)
        send_joining_notes(trip, places)
        send_missing(trip, places)
        decide_if_short(trip, places)
    send_kit_late(places)
    send_leader_thanks(places)
    _tell_watchers(places)
    _watch_budgets(places)
    _drop_gone_leaders(places)
    _chase_late_payers(places)
    chase_late_deposits(places)


def _tell_watchers(places: TripPlaces) -> None:
    """Whoever asked to be told when sign-ups open is told once they have, and the request is over."""
    for trip in places.record.trips.values():
        if not trip.watchers or not trip.is_open(places.now):
            continue
        for member_id in list(trip.watchers):
            member = places.record.member(member_id)
            if member is None or not member.active or trip.booking_of(member_id) is not None:
                trip.watchers.remove(member_id)
            elif not places.waiting_to_open(trip, member):
                trip.watchers.remove(member_id)
                places.notices.append(Notice(tell.SIGNUPS_OPEN, member_id, trip.id))


def _watch_budgets(places: TripPlaces) -> None:
    """The contacts are told once when a trip's costs go over its budget, and again only after it has
    been within it. A cancelled trip tells nobody (but notes when it is within); settled ones are left."""
    for trip in places.record.trips.values():
        ledger = places.record.ledgers.get(trip.id)
        if trip.budget_pence is None:
            trip.over_budget_told = False
            continue
        if ledger is not None and ledger.settled is not None:
            continue
        spent = sum(cost.amount_pence for cost in ledger.costs) if ledger is not None else 0
        allowed = allowed_pence(trip)
        if spent <= allowed:
            trip.over_budget_told = False
        elif not trip.over_budget_told and not trip.cancelled:
            trip.over_budget_told = True
            symbol = places.settings.currency_symbol
            places.notices.append(Notice(tell.OVER_BUDGET, None, trip.id,
                                         {"spent": show_amount(spent, symbol),
                                          "planned": show_amount(allowed, symbol)}))


def _drop_gone_leaders(places: TripPlaces) -> None:
    """A leader who is no longer going stops leading; the contacts are told. A cancelled trip keeps its leader."""
    for trip in places.record.trips.values():
        if trip.leader_id is None or trip.cancelled or trip.is_going(trip.leader_id):
            continue
        member = places.record.member(trip.leader_id)
        trip.leader_id = None
        places.notices.append(Notice(tell.LEADER_GONE, None, trip.id,
                                     {"leader_name": member.name if member else "The leader"}))


def skip_sheet_if_late(trip: Trip, places: TripPlaces) -> None:
    """A trip made or moved after its sheet time never gets a sheet."""
    when = sheet_time(trip, places.settings)
    if when is not None and places.now >= when:
        trip.sheet_sent = True


def _send_trip_sheet(trip: Trip, places: TripPlaces) -> None:
    when = sheet_time(trip, places.settings)
    if when is None or trip.sheet_sent or places.now < when:
        return
    trip.sheet_sent = True
    text = sheet_text(places.record, trip, places.settings)
    places.notices.append(Notice(tell.TRIP_SHEET, None, trip.id, {"sheet": text}))


def _chase_late_payers(places: TripPlaces) -> None:
    """Once per settlement, a member whose pay-by date is over with a payment unpaid is told, and so
    are the trip's contacts. The date lasts until midnight at the end of that day where the member is."""
    for trip_id, ledger in places.record.ledgers.items():
        settled = ledger.settled
        trip = places.record.trips.get(trip_id)
        if not settled or not settled.get("pay_by") or trip is None:
            continue
        day = datetime.strptime(settled["pay_by"], "%Y-%m-%d").date() + timedelta(days=1)
        told = settled.setdefault("late_told", [])
        unpaid: dict[int, list[dict]] = {}
        for payment in settled["payments"]:
            if not payment.get("paid") and left_of(payment) > 0:
                unpaid.setdefault(payment["from"], []).append(payment)
        for member_id, payments in unpaid.items():
            member = places.record.member(member_id)
            zone = member_zone(member, places.settings.zone)
            if member_id in told or places.now < datetime.combine(day, time(0, 0), tzinfo=zone):
                continue
            told.append(member_id)
            symbol = places.settings.currency_symbol
            names = [_name_of(places, p["to"]) for p in payments]
            details = {"amount": show_amount(sum(left_of(p) for p in payments), symbol),
                       "payments": "; ".join(f"{show_amount(left_of(p), symbol)} to {name}"
                                             for p, name in zip(payments, names)),
                       "payee": ", ".join(names)}
            places.notices.append(Notice(tell.PAY_LATE, member_id, trip.id, details))
            places.notices.append(Notice(tell.PAY_LATE_CONTACTS, None, trip.id,
                                         {**details, "member_name": member.name if member else "A member"}))


def _name_of(places: TripPlaces, member_id: int) -> str:
    member = places.record.member(member_id)
    return member.name if member else "Former member"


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
