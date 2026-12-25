"""What the club still needs from the people going: who lacks what, and the mails that ask."""

from __future__ import annotations

from datetime import datetime, timedelta

from . import notices as tell, questions
from .clock import member_zone, trip_date
from .deposit_watch import missing_pence
from .money import show_amount
from .notices import Notice
from .places import TripPlaces
from .records import ClubRecord, Member, Trip

ORDER = ("phone", "emergency", "answers", "deposit", "diet")
ASK_GAP = timedelta(hours=24)


def missing_for(places: TripPlaces, trip: Trip, member: Member) -> list[str]:
    record, found = places.record, []
    if not member.phone:
        found.append("phone")
    if not member.emergency:
        found.append("emergency")
    if (questions.missing(trip, member.id)
            and not questions.too_late(trip, member, places.now, places.settings.zone)):
        found.append("answers")
    if missing_pence(record, trip, member.id):
        found.append("deposit")
    plan = record.meal_plans.get(trip.id)
    if plan is not None and plan.meals and member.id not in record.diets:
        found.append("diet")
    return found


def lines_for(places: TripPlaces, trip: Trip, member: Member) -> str:
    """One line for each thing, in the order of `ORDER`."""
    lines = []
    for word in missing_for(places, trip, member):
        if word == "phone":
            lines.append("Your phone number")
        elif word == "emergency":
            lines.append("Somebody to ring in an emergency")
        elif word == "answers":
            mine = questions.missing(trip, member.id)
            lines += [f"Your answer to: {q['text']}" for q in trip.questions if q["id"] in mine]
        elif word == "deposit":
            lines.append("Your deposit: " + show_amount(missing_pence(places.record, trip, member.id),
                                                        places.settings.currency_symbol))
        else:
            lines.append("What you eat")
    return "\n".join(lines)


def people(places: TripPlaces, trip: Trip) -> list[tuple[Member, list[str]]]:
    found = []
    for booking in trip.going:
        member = places.record.member(booking.member_id)
        if member is None or not member.active or member.forgotten:
            continue
        words = missing_for(places, trip, member)
        if words:
            found.append((member, words))
    return found


def _send(places: TripPlaces, trip: Trip, member: Member, timed: bool = False) -> None:
    trip.missing_asked[member.id] = places.now.isoformat()
    places.notices.append(Notice(tell.MISSING, member.id, trip.id,
                                 {"missing_lines": lines_for(places, trip, member)}, timed=timed))


def ask(places: TripPlaces, trip: Trip) -> int:
    """Mail everyone with something missing, but not somebody asked in the last 24 hours."""
    count = 0
    for member, _ in people(places, trip):
        if member.id == places.doer and not member.own_copies:
            continue
        before = trip.missing_asked.get(member.id)
        if before is not None and places.now < datetime.fromisoformat(before) + ASK_GAP:
            continue
        _send(places, trip, member)
        count += 1
    return count


def send_time(trip: Trip, places: TripPlaces, member: Member | None) -> datetime | None:
    days = places.settings.missing_days
    if days is None:
        return None
    zone = member_zone(member, places.settings.zone)
    day = trip_date(trip, member, places.settings.zone) - timedelta(days=days)
    return datetime(day.year, day.month, day.day, places.settings.reminder_hour, tzinfo=zone)


def send_due(trip: Trip, places: TripPlaces) -> None:
    """Once for a trip, when their time comes (at once for a late arrival), if something is missing."""
    if places.settings.missing_days is None:
        return
    for booking in trip.going:
        member = places.record.member(booking.member_id)
        if member is None or booking.member_id in trip.missing_timed or places.now < send_time(trip, places, member):
            continue
        trip.missing_timed.append(member.id)
        if member.active and not member.forgotten and missing_for(places, trip, member):
            _send(places, trip, member, timed=True)
