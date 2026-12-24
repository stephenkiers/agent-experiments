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
from .records import Member, Trip, amount_as_float
from . import zones


def reminder_time(trip: Trip, places: TripPlaces, member: Member | None = None) -> datetime:
    """`reminder_days` before the trip's day, at `reminder_hour`:00, where the member is: in their own
    time zone, or else the club's."""
    settings = places.settings
    zone = zones.zone_of(member, settings)
    day = zones.date_of(trip.starts_at, zone) - timedelta(days=settings.reminder_days)
    return zones.at_hour(day, settings.reminder_hour, zone).astimezone(trip.starts_at.tzinfo)


def send_reminders(places: TripPlaces) -> None:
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
        _send_trip_sheet(trip, places)
    _chase_late_payments(places)


def _send_due_reminders(trip: Trip, places: TripPlaces) -> None:
    """One reminder per place-holder per trip, at the hour that suits where they are; someone given a
    place later gets it at once."""
    if places.now >= reminder_time(trip, places):
        late_reminders = trip.reminder_round_done
        trip.reminder_round_done = True
    else:
        late_reminders = False
    due = [member_id for member_id in _people_to_remind(trip)
           if places.now >= reminder_time(trip, places, places.record.member(member_id))]
    if not due:
        return
    if late_reminders and getattr(places.settings, "digest_late_reminders", False):
        _send_late_reminder_digest(trip, places)
        return
    for member_id in due:
        if member_id not in trip.reminded:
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


def _chase_late_payments(places: TripPlaces) -> None:
    """A settled trip with a date to pay by: once the date is over where a member is, they are told about
    their payments not yet made, and the trip's contacts are told of it; each once per settlement."""
    symbol = places.settings.currency_symbol
    for trip_id, ledger in places.record.ledgers.items():
        settled = ledger.settled
        trip = places.record.trips.get(trip_id)
        if not settled or not settled.get("pay_by") or trip is None:
            continue
        told = settled.setdefault("late_told", [])
        day = date.fromisoformat(settled["pay_by"])
        for member_id in dict.fromkeys(p["from"] for p in settled["payments"]):
            member = places.record.member(member_id)
            owed = [p for p in settled["payments"] if p["from"] == member_id and not p.get("paid")]
            if member is None or member_id in told or not owed:
                continue
            if places.now < zones.end_of_day(day, zones.zone_of(member, places.settings)):
                continue
            told.append(member_id)
            lines = "\n".join(f"{amount_as_float(p['amount_pence'], symbol)} to {_name(places, p['to'])}"
                              for p in owed)
            total = amount_as_float(sum(p["amount_pence"] for p in owed), symbol)
            payees = " and ".join(dict.fromkeys(_name(places, p["to"]) for p in owed))
            details = {"payments": lines, "amount": total, "payee": payees}
            places.notices.append(Notice(tell.PAY_LATE, member_id, trip.id, details))
            places.notices.append(Notice(tell.PAY_LATE_CONTACTS, None, trip.id, {**details, "person": member.name}))


def _name(places: TripPlaces, member_id: int) -> str:
    member = places.record.member(member_id)
    return member.name if member else "Former member"


def sheet_time(trip: Trip, settings) -> datetime | None:
    """When the leaders' sheet is due: `trip_sheet_hour` club time on the day before the trip's date."""
    if settings.trip_sheet_hour is None:
        return None
    day = zones.date_of(trip.starts_at, settings.zone) - timedelta(days=1)
    return zones.at_hour(day, settings.trip_sheet_hour, settings.zone)


def _send_trip_sheet(trip: Trip, places: TripPlaces) -> None:
    """Once per trip, to its contacts; not for a trip made or moved after its sheet time."""
    due = sheet_time(trip, places.settings)
    if due is None or trip.sheet_sent or places.now < due:
        return
    trip.sheet_sent = True
    if trip.changed_at is not None and trip.changed_at > due:
        return
    places.notices.append(Notice(tell.TRIP_SHEET, None, trip.id))
