"""The walks a member has done."""

from __future__ import annotations

import re

from .clock import trip_date, write_time
from .refusals import bad_request, not_found


def routes(office):
    return [
        ("GET", r"/me/history", lambda caller, body, query: mine(office, caller, query)),
        ("GET", r"/members/(\d+)/history",
         lambda caller, body, query, member_id: theirs(office, caller, int(member_id), query)),
    ]


def stars_of(trip, member_id):
    from .feedback import stars_of as given
    return given(trip, member_id)


def _year(query: dict | None) -> str | None:
    wanted = (query or {}).get("year")
    if not wanted:
        return None
    if not re.fullmatch(r"\d{4}", wanted[0]):
        raise bad_request("The year must be four figures, such as 2027.", "year_bad")
    return wanted[0]


def walks(office, book, member, grade: str | None = None) -> int:
    """How many walks count for this member (the `count` of their history), all years; with a grade, only walks
    of that grade or a harder one."""
    from .checks import GRADES
    floor = GRADES.index(grade) if grade else None
    count = 0
    for trip in office.record.trips.values():
        if trip.cancelled or not trip.has_started(book.now) or not trip.is_going(member.id):
            continue
        if floor is not None and (trip.grade not in GRADES or GRADES.index(trip.grade) < floor):
            continue
        mark = trip.register.get(member.id)
        if mark is None or mark["present"] is not False:
            count += 1
    return count


def missing(office, book, trip, member) -> int:
    """How many more walks this member would need before they could sign up for the trip."""
    if not trip.needs_trips:
        return 0
    return max(0, trip.needs_trips - walks(office, book, member, trip.needs_trips_grade))


def _history(office, book, member, viewer, year: str | None) -> dict:
    rows, count, tenths = [], 0, 0
    trips = sorted(office.record.trips.values(), key=lambda one: (one.starts_at, one.id), reverse=True)
    for trip in trips:
        if trip.cancelled or not trip.has_started(book.now):
            continue
        booking = next((item for item in trip.going if item.member_id == member.id), None)
        if booking is None:
            continue
        day = trip_date(trip, member, office.settings.zone).isoformat()
        if year is not None and not day.startswith(year):
            continue
        mark = trip.register.get(member.id)
        present = None if mark is None else mark["present"]
        leader = office.record.member(trip.leader_id) if trip.leader_id is not None else None
        rows.append({"id": trip.id, "title": trip.title, "starts_at": write_time(trip.starts_at), "date": day,
                     "grade": trip.grade, "distance_km": trip.distance_km,
                     "leader_name": (leader.shown_to(viewer) if leader else "Former member")
                     if trip.leader_id is not None else None,
                     "guest_name": booking.guest_name or None, "guests": booking.names, "present": present,
                     "stars": stars_of(trip, member.id) if viewer.id == member.id else None})
        if present is not False:
            count += 1
            tenths += round((trip.distance_km or 0) * 10)
    total = tenths // 10 if tenths % 10 == 0 else tenths / 10
    return {"trips": rows, "count": count, "distance_km": total}


def mine(office, caller, query) -> dict:
    with office._work() as book:
        viewer = office._who(book, caller)
        return _history(office, book, viewer, viewer, _year(query))


def theirs(office, caller, member_id: int, query) -> dict:
    with office._work() as book:
        organiser = office._organiser(book, caller)
        member = office.record.member(member_id)
        if member is None or not member.active:
            raise not_found("member")
        return _history(office, book, member, organiser, _year(query))
