"""What our leaders have done: the figures for the yearly meeting, and a thank-you mail after each trip."""

from __future__ import annotations

from datetime import datetime, time, timedelta

from . import audit
from .audit import Entry
from .clock import trip_date, write_time, zone_of
from .feedback import average, counted
from .history import _year
from .register import guests_there
from .records import Trip

LATEST_DAYS = 30


def routes(office):
    return [
        ("GET", r"/leaders", lambda caller, body, query: everyone(office, caller, query)),
        ("GET", r"/me/leading", lambda caller, body, query: mine(office, caller, query)),
    ]


def owner(record, trip: Trip) -> int | None:
    """Who a trip belongs to: whoever led it, unless they are marked absent."""
    if trip.leader_id is None:
        return None
    mark = trip.register.get(trip.leader_id)
    if mark is not None and mark["present"] is False:
        return None
    return trip.leader_id


def heads(trip: Trip) -> tuple[int, int]:
    """(people taken along, people marked absent), guests included, the leader left out of the first."""
    along = away = 0
    for booking in trip.going:
        mark = trip.register.get(booking.member_id)
        here = mark is None or mark["present"] is not False
        guests = guests_there(trip, booking.member_id)
        absent_guests = sum(1 for _, there in guests or [] if not there)
        away += (0 if here else 1) + absent_guests
        if booking.member_id != trip.leader_id:
            along += (1 if here else 0)
        along += len(booking.guests) - absent_guests
    return along, away


def _distance(tenths: int):
    return tenths // 10 if tenths % 10 == 0 else tenths / 10


def _figures(trips: list[Trip]) -> dict:
    people = no_shows = tenths = 0
    stars = []
    for trip in trips:
        along, away = heads(trip)
        people += along
        no_shows += away
        tenths += round((trip.distance_km or 0) * 10)
        stars.extend(counted(trip))
    return {"trips": len(trips), "people": people, "no_shows": no_shows, "distance_km": _distance(tenths),
            "average": average(stars), "_stars": len(stars)}


def _belonging(office, book, year: str | None) -> list[Trip]:
    zone = office.settings.zone
    found = []
    for trip in sorted(office.record.trips.values(), key=lambda one: (one.starts_at, one.id)):
        if trip.cancelled or not trip.has_started(book.now):
            continue
        if year is not None and not trip_date(trip, None, zone).isoformat().startswith(year):
            continue
        found.append(trip)
    return found


def everyone(office, caller, query) -> dict:
    with office._work() as book:
        office._organiser(book, caller)
        zone = office.settings.zone
        wanted = _year(query) or str(book.now.astimezone(zone).year)
        by_leader: dict[int, list[Trip]] = {}
        nobody = 0
        for trip in _belonging(office, book, wanted):
            who = owner(office.record, trip)
            if who is None:
                nobody += 1
            else:
                by_leader.setdefault(who, []).append(trip)
        rows = []
        for member_id, trips in by_leader.items():
            person = office.record.member(member_id)
            figures = _figures(trips)
            figures.pop("_stars")
            rows.append({"member_id": member_id, "name": person.name if person else "Former member", **figures})
        rows.sort(key=lambda row: (-row["trips"], row["member_id"]))
        return {"year": int(wanted), "leaders": rows, "no_leader": nobody}


def mine(office, caller, query) -> dict:
    with office._work() as book:
        viewer = office._who(book, caller)
        year = _year(query)
        trips = [trip for trip in _belonging(office, book, year) if owner(office.record, trip) == viewer.id]
        figures = _figures(trips)
        if not viewer.organiser and figures.pop("_stars") < 3:
            figures["average"] = None
        figures.pop("_stars", None)
        zone = office.settings.zone
        coming = sorted((trip for trip in office.record.trips.values()
                         if trip.leader_id == viewer.id and not trip.cancelled and not trip.has_started(book.now)),
                        key=lambda one: (one.starts_at, one.id))
        figures["to_come"] = [{"id": trip.id, "title": trip.title, "starts_at": write_time(trip.starts_at),
                               "date": trip_date(trip, None, zone).isoformat(), "people_going": trip.people_going()}
                              for trip in coming]
        return figures


def thank(trip: Trip, book) -> None:
    """Once for a trip, `leader_thanks_days` days after its last day at `reminder_hour`, where its leader is."""
    days = book.settings.leader_thanks_days
    if days is None or trip.thanked or trip.cancelled or trip.leader_id is None:
        return
    member = book.record.member(trip.leader_id)
    if member is None or not member.active or owner(book.record, trip) is None:
        return
    zone = zone_of(member, book.settings.zone)
    day = trip_date(trip, member, book.settings.zone) + timedelta(days=trip.days - 1 + days)
    due = datetime.combine(day, time(book.settings.reminder_hour), tzinfo=zone)
    if book.now < due or book.now - due > timedelta(days=LATEST_DAYS):
        return
    trip.thanked = True
    along, _ = heads(trip)
    lines = [f"People: {along}"]
    items = counted(trip)
    if len(items) >= 3:
        lines.append(f"Stars: {average(items):.1f}")
    book.rows.append(Entry(audit.LEADER_THANKS, member.id, trip.id, {"figures": "\n".join(lines)}))
