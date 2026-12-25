"""Ask to be told when sign-ups open."""

from __future__ import annotations

from .refusals import Refusal, bad_request


def routes(office):
    return [("POST", r"/trips/(\d+)/watch", lambda caller, body, query, trip_id: watch(office, caller, int(trip_id), body))]


def watch(office, caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        member = office._who(book, caller)
        trip = office._trip(trip_id)
        wanted = body.get("watch", True) if isinstance(body, dict) else True
        if not isinstance(wanted, bool):
            raise bad_request("`watch` must be true or false.", "watch_bad")
        office._intend(book, member, "stopped asking to be told when a trip opens" if not wanted
                       else "asked to be told when a trip opens", member=member, trip=trip)
        if not wanted:
            if member.id in trip.watchers:
                trip.watchers.remove(member.id)
                office._did(book, member, "stopped asking to be told when a trip opens", member=member, trip=trip)
            return {}
        if trip.lookup(member.id) is not None:
            raise Refusal(409, "You already have a booking on this trip.", "already_booked")
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled.", "trip_cancelled")
        if trip.has_started(book.now):
            raise Refusal(409, "This trip has already started.", "trip_started")
        opens = book.signup_opens_at(trip, member)
        if opens is None or book.now >= opens:
            raise Refusal(409, "Sign-ups for this trip are open already.", "already_open")
        if member.id not in trip.watchers:
            trip.watchers.append(member.id)
            office._did(book, member, "asked to be told when a trip opens", member=member, trip=trip)
        return {}
