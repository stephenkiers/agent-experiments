"""The waiting list in the order organisers choose."""

from __future__ import annotations

from .clock import write_time
from .refusals import Refusal, bad_request


def routes(office):
    return [
        ("PUT", r"/trips/(\d+)/waiting", lambda caller, body, query, trip_id: put(office, caller, int(trip_id), body)),
        ("GET", r"/trips/(\d+)/waiting", lambda caller, body, query, trip_id: get(office, caller, int(trip_id))),
    ]


def put(office, caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        organiser = office._organiser(book, caller)
        trip = office._trip(trip_id)
        ids = body.get("member_ids")
        if not isinstance(ids, list) or any(isinstance(one, bool) or not isinstance(one, int) for one in ids):
            raise bad_request("The waiting list must be given as a list of member numbers.", "member_ids_bad")
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so its waiting list cannot change.", "trip_cancelled")
        if trip.has_started(book.now):
            raise Refusal(409, "This trip has already started, so its waiting list cannot change.", "trip_started")
        office._intend(book, organiser, "changed the order of the waiting list", trip=trip)
        now = [item.member_id for item in trip.waiting]
        if len(ids) != len(set(ids)) or set(ids) != set(now):
            raise Refusal(409, "That is not the waiting list as it is now, so the order is unchanged.",
                          "waiting_changed")
        by_member = {item.member_id: item for item in trip.waiting}
        if ids != now:
            trip.waiting[:] = [by_member[one] for one in ids]
            office._did(book, organiser, "changed the order of the waiting list", trip=trip)
        return {}


def get(office, caller, trip_id: int) -> dict:
    with office._work() as book:
        office._organiser(book, caller)
        trip = office._trip(trip_id)
        rows = []
        for item in trip.waiting:
            member = office.record.member(item.member_id)
            rows.append({"member_id": item.member_id, "name": member.name if member else "Former member",
                         "guest_name": item.guest_name, "guests": item.names,
                         "since": write_time(item.since) if item.since else None,
                         "offered": book.has_lapsed(trip, item.member_id),
                         "away": book.away_for(trip, item.member_id) is not None})
        return {"waiting": rows}
