"""What somebody who dropped out had taken is kept for them for a day; an organiser can free it sooner."""

from __future__ import annotations

from .core import free_kept
from .refusals import Refusal, bad_request, not_found


def routes(office):
    return [("POST", r"/trips/(\d+)/kept/release",
             lambda caller, body, query, trip_id: release(office, caller, int(trip_id), body))]


def release(office, caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        who = office._organiser(book, caller)
        trip = office._trip(trip_id)
        body = body if isinstance(body, dict) else {}
        member_id = body.get("member_id")
        if isinstance(member_id, bool) or not isinstance(member_id, int):
            raise bad_request("Please give the member number of the person.", "member_id_bad")
        member = office.record.member(member_id)
        if member is None:
            raise not_found("member")
        office._intend(book, who, "freed what was kept for a member", member=member, trip=trip)
        if member_id not in trip.kept:
            raise Refusal(409, "Nothing is kept for this person on this trip.", "nothing_kept")
        del trip.kept[member_id]
        free_kept(trip, book)
        office._did(book, who, "freed what was kept for a member", member=member, trip=trip)
        return {}
