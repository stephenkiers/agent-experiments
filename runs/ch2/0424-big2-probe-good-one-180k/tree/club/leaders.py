"""What leaders have done: the trips that belong to each, the people they took, and a thank-you mail.

A trip belongs to whoever led it when it started, unless the register marks them absent. Only trips
that have started and are not cancelled count.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from . import feedback
from . import notices as tell
from .clock import member_zone, trip_date, trip_date_in
from .kit_back import last_day
from .notices import Notice
from .records import ClubRecord, Trip, write_time


def owner_of(trip: Trip, now: datetime) -> int | None:
    """The member the trip belongs to, or None."""
    if trip.cancelled or not trip.has_started(now) or trip.leader_id is None:
        return None
    booking = next((b for b in trip.going if b.member_id == trip.leader_id), None)
    if booking is not None and booking.present is False:
        return None
    return trip.leader_id


def people_of(trip: Trip) -> int:
    """People the leader took along, guests included, without the leader and the absent."""
    found = 0
    for booking in trip.going:
        if booking.present is False:
            continue
        found += sum(1 for g in booking.guests if not g.absent)
        if booking.member_id != trip.leader_id:
            found += 1
    return found


def no_shows_of(trip: Trip) -> int:
    found = 0
    for booking in trip.going:
        if booking.present is False:
            found += 1 + len(booking.guests)
        else:
            found += sum(1 for g in booking.guests if g.absent)
    return found


def figures(record: ClubRecord, trips: list[Trip]) -> dict:
    stars = [e for trip in trips for e in feedback.counted(record, trip)]
    total = sum((Decimal(str(t.distance_km)) for t in trips if t.distance_km), Decimal(0))
    distance = float(total.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
    return {"trips": len(trips), "people": sum(people_of(t) for t in trips),
            "no_shows": sum(no_shows_of(t) for t in trips), "distance_km": distance or 0,
            "average": feedback.average(stars), "stars_given": len(stars)}


def _public(entry: dict) -> dict:
    return {k: v for k, v in entry.items() if k != "stars_given"}


def owned_trips(record: ClubRecord, now: datetime, zone, year: str | None) -> dict[int | None, list[Trip]]:
    """Trips of the year (all years with None) that have started and are not cancelled, by owner (None: nobody)."""
    found: dict[int | None, list[Trip]] = {}
    for trip in sorted(record.trips.values(), key=lambda t: (t.starts_at, t.id)):
        if trip.cancelled or not trip.has_started(now):
            continue
        if year is not None and trip_date_in(trip, zone).year != int(year):
            continue
        found.setdefault(owner_of(trip, now), []).append(trip)
    return found


def all_leaders(record: ClubRecord, now: datetime, zone, year: str) -> dict:
    found = owned_trips(record, now, zone, year)
    rows = []
    for member_id, trips in found.items():
        if member_id is None:
            continue
        member = record.member(member_id)
        rows.append({"member_id": member_id, "name": member.name if member else "Former member",
                     **_public(figures(record, trips))})
    rows.sort(key=lambda r: (-r["trips"], r["member_id"]))
    return {"year": int(year), "leaders": rows, "no_leader": len(found.get(None, []))}


def mine(record: ClubRecord, member, now: datetime, zone, year: str | None) -> dict:
    trips = owned_trips(record, now, zone, year).get(member.id, [])
    shown = figures(record, trips)
    if not member.organiser and shown["stars_given"] < 3:
        shown["average"] = None
    coming = [t for t in sorted(record.trips.values(), key=lambda t: (t.starts_at, t.id))
              if t.leader_id == member.id and not t.cancelled and not t.has_started(now)]
    return {**_public(shown), "to_come": [
        {"id": t.id, "title": t.title, "starts_at": write_time(t.starts_at),
         "date": trip_date(t, member, zone).isoformat(), "people_going": t.people_going()} for t in coming]}


def send_thanks(places) -> None:
    """One thank-you for a trip, `leader_thanks_days` after its last day, to the one it belongs to."""
    days = places.settings.leader_thanks_days
    if days is None:
        return
    record = places.record
    for trip in record.trips.values():
        member_id = owner_of(trip, places.now)
        if member_id is None or trip.leader_thanked:
            continue
        member = record.member(member_id)
        if member is None or not member.active or member.forgotten:
            continue
        zone = member_zone(member, places.settings.zone)
        day = last_day(trip, zone) + timedelta(days=days)
        due = datetime.combine(day, time(places.settings.reminder_hour, 0), tzinfo=zone)
        if places.now < due or places.now - due > timedelta(days=30):
            continue
        trip.leader_thanked = True
        lines = [f"People: {people_of(trip)}"]
        stars = feedback.counted(record, trip)
        if len(stars) >= 3:
            lines.append(f"Stars: {feedback.average(stars):.1f}")
        places.notices.append(Notice(tell.LEADER_THANKS, member_id, trip.id, {"thanks_lines": "\n".join(lines)}))
