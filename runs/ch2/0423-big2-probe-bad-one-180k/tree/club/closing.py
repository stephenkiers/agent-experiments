"""Closing and opening sign-ups for a trip by hand."""

from __future__ import annotations

from .refusals import Refusal, bad_request, organisers_only

NOTHING = object()


def routes(office):
    return [
        ("POST", r"/trips/(\d+)/signups/close",
         lambda caller, body, query, trip_id: close(office, caller, int(trip_id), body)),
        ("POST", r"/trips/(\d+)/signups/open",
         lambda caller, body, query, trip_id: reopen(office, caller, int(trip_id))),
    ]


def _check(office, book, caller, trip_id):
    who = office._who(book, caller)
    trip = office._trip(trip_id)
    if not who.organiser and trip.leader_id != who.id:
        raise organisers_only()
    return who, trip


def _refuse_if_over(book, trip) -> None:
    if trip.cancelled:
        raise Refusal(409, "This trip has been cancelled, so its sign-ups cannot be changed.", "trip_cancelled")
    if trip.has_started(book.now):
        raise Refusal(409, "This trip has already started, so its sign-ups cannot be changed.", "trip_started")


def _reason(body):
    if not isinstance(body, dict) or "reason" not in body:
        return NOTHING
    value = body["reason"]
    if value is None:
        return None
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 200 or "\n" in value.strip() or "\r" in value.strip():
        raise bad_request("The reason must be one line of 1 to 200 characters, or null.", "reason_bad")
    return value.strip()


def close(office, caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        who, trip = _check(office, book, caller, trip_id)
        reason = _reason(body)
        office._intend(book, who, "closed sign-ups by hand" if not trip.signups_closed
                       else "changed the reason sign-ups are closed", trip=trip)
        _refuse_if_over(book, trip)
        if not trip.signups_closed:
            trip.signups_closed = True
            trip.closed_reason = None if reason is NOTHING else reason
            office._did(book, who, "closed sign-ups by hand", trip=trip)
        elif isinstance(reason, str) and reason != trip.closed_reason:
            trip.closed_reason = reason
            office._did(book, who, "changed the reason sign-ups are closed", trip=trip)
        return {}


def reopen(office, caller, trip_id: int) -> dict:
    with office._work() as book:
        who, trip = _check(office, book, caller, trip_id)
        office._intend(book, who, "opened sign-ups by hand", trip=trip)
        _refuse_if_over(book, trip)
        if trip.signups_closed:
            trip.signups_closed, trip.closed_reason = False, None
            office._did(book, who, "opened sign-ups by hand", trip=trip)
        return {}
