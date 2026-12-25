"""What the club's leaders have done: who led how many trips, with how many people, for the yearly thanks.

Nothing is kept but whether a trip's leader has been thanked: every figure is worked out from the trips
as they stand, so a register or stars put right later change them at once.

A trip belongs to the member who led it when it started, unless that member is marked absent on it.
Only trips that have started and are not cancelled belong to anyone.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING

from . import notices as tell
from .clock import member_zone, write_time
from .feedback import SHOWN_FROM, average_of, counted
from .notices import Notice
from .records import ClubRecord, Feedback, Member, Trip
from .settings import ClubSettings
from .trip_days import first_day, last_day

if TYPE_CHECKING:
    from .places import TripPlaces

THANKS_KEPT = timedelta(days=30)  # a thanks whose hour is further back than this is not sent


def owner_of(trip: Trip, now: datetime) -> int | None:
    """The member the trip belongs to; None when it belongs to nobody."""
    if trip.cancelled or not trip.has_started(now) or trip.leader_id is None:
        return None
    booking = next((b for b in trip.going if b.member_id == trip.leader_id), None)
    if booking is None or booking.present is False:
        return None
    return trip.leader_id


def owned_trips(record: ClubRecord, now: datetime) -> tuple[dict[int, list[Trip]], int]:
    """(trips by the member they belong to, how many belong to nobody), among started, uncancelled trips."""
    by_member: dict[int, list[Trip]] = {}
    nobody = 0
    for trip in sorted(record.trips.values(), key=lambda t: (t.starts_at, t.id)):
        if trip.cancelled or not trip.has_started(now):
            continue
        owner = owner_of(trip, now)
        if owner is None:
            nobody += 1
        else:
            by_member.setdefault(owner, []).append(trip)
    return by_member, nobody


def in_year(trips: list[Trip], zone, year: str | None) -> list[Trip]:
    if year is None:
        return list(trips)
    return [trip for trip in trips if f"{first_day(trip, zone).year:04d}" == year]


def people_and_no_shows(trip: Trip, leader_id: int) -> tuple[int, int]:
    """(people taken along, people marked absent), guests included, the leader left out of both."""
    people = no_shows = 0
    for booking in trip.going:
        away = booking.present is False
        if booking.member_id != leader_id:
            if away:
                no_shows += 1
            else:
                people += 1
        for guest in booking.guests:
            if away or guest.present is False:
                no_shows += 1
            else:
                people += 1
    return people, no_shows


def _stars(trips: list[Trip]) -> list[Feedback]:
    return [item for trip in trips for item in counted(trip)]


def figures(trips: list[Trip], leader_id: int, hide_average: bool = False) -> dict:
    people = no_shows = 0
    for trip in trips:
        more, away = people_and_no_shows(trip, leader_id)
        people, no_shows = people + more, no_shows + away
    stars = _stars(trips)
    distance = round(sum(trip.distance_km or 0 for trip in trips), 1) or 0
    average = average_of(stars)
    if hide_average and len(stars) < SHOWN_FROM:
        average = None
    return {"trips": len(trips), "people": people, "no_shows": no_shows, "distance_km": distance,
            "average": average}


def leaders_report(record: ClubRecord, settings: ClubSettings, now: datetime, year: str) -> dict:
    by_member, _ = owned_trips(record, now)
    zone = settings.zone
    entries = []
    for member_id, trips in by_member.items():
        trips = in_year(trips, zone, year)
        if not trips:
            continue
        member = record.member(member_id)
        entries.append({"member_id": member_id, "name": member.shown_name if member else "Former member",
                        **figures(trips, member_id)})
    entries.sort(key=lambda entry: (-entry["trips"], entry["member_id"]))
    nobody = 0
    for trip in record.trips.values():
        if (not trip.cancelled and trip.has_started(now) and owner_of(trip, now) is None
                and f"{first_day(trip, zone).year:04d}" == year):
            nobody += 1
    return {"year": int(year), "leaders": entries, "no_leader": nobody}


def my_leading(record: ClubRecord, settings: ClubSettings, now: datetime, me: Member, year: str | None) -> dict:
    by_member, _ = owned_trips(record, now)
    trips = in_year(by_member.get(me.id, []), settings.zone, year)
    reply = figures(trips, me.id, hide_average=not me.organiser)
    coming = sorted((t for t in record.trips.values()
                     if t.leader_id == me.id and not t.cancelled and not t.has_started(now)),
                    key=lambda t: (t.starts_at, t.id))
    zone = member_zone(me.timezone, settings.zone)
    reply["to_come"] = [{"id": t.id, "title": t.title, "starts_at": write_time(t.starts_at),
                         "date": _day(t, zone).isoformat(), "people_going": t.people_going()} for t in coming]
    return reply


def _day(trip: Trip, zone) -> date:
    return first_day(trip, zone)


# ----- the thanks mail ---------------------------------------------------------------------------


def thanks_time(trip: Trip, record: ClubRecord, settings: ClubSettings, leader_id: int) -> datetime | None:
    """`leader_thanks_days` after the trip's last day at `reminder_hour`:00, both where the leader is."""
    if settings.leader_thanks_days is None:
        return None
    member = record.member(leader_id)
    zone = member_zone(member.timezone if member else None, settings.zone)
    try:
        day = last_day(trip, zone) + timedelta(days=settings.leader_thanks_days)
        local = datetime(day.year, day.month, day.day, settings.reminder_hour, tzinfo=zone)
        return local.astimezone(trip.starts_at.tzinfo)
    except (OverflowError, ValueError):
        return None


def send_leader_thanks(places: TripPlaces) -> None:
    """One mail per trip to whoever it belongs to, once the hour has come and not more than 30 days after."""
    settings, record, now = places.settings, places.record, places.now
    if settings.leader_thanks_days is None:
        return
    for trip in record.trips.values():
        if trip.leader_thanked:
            continue
        owner = owner_of(trip, now)
        if owner is None:
            continue
        member = record.member(owner)
        if member is None or not member.active:
            continue
        due = thanks_time(trip, record, settings, owner)
        if due is None or now < due or now - due > THANKS_KEPT:
            continue
        trip.leader_thanked = True
        people, _ = people_and_no_shows(trip, owner)
        stars = counted(trip)
        line = f"Stars: {average_of(stars)}\n" if len(stars) >= SHOWN_FROM else ""
        places.notices.append(Notice(tell.LEADER_THANKS, owner, trip.id, {"people": people, "stars_line": line}))
