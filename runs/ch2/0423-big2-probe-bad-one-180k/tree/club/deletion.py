"""Delete a trip that was made by mistake. Only its number, title, start, and who deleted it are kept."""

from __future__ import annotations

from .clock import write_time
from .refusals import Refusal


def routes(office):
    return [
        ("DELETE", r"/trips/(\d+)", lambda caller, body, query, trip_id: delete(office, caller, int(trip_id))),
        ("GET", r"/trips/deleted", lambda caller, body, query: listed(office, caller)),
    ]


def _why_not(office, book, trip) -> str | None:
    if not trip.cancelled and (trip.going or trip.waiting):
        return "Somebody is going or waiting on this trip, so it cannot be deleted. Cancel it first."
    if not trip.cancelled and trip.has_started(book.now):
        return "This trip has started, so it cannot be deleted."
    sheet = office.record.ledgers.get(trip.id)
    if trip.deposits or (sheet is not None and (sheet.costs or sheet.settled is not None)):
        return "This trip has a cost, a deposit or settled accounts, so it cannot be deleted."
    return None


def delete(office, caller, trip_id: int) -> dict:
    with office._work() as book:
        organiser = office._organiser(book, caller)
        trip = office._trip(trip_id)
        office._intend(book, organiser, "deleted a trip", trip=trip)
        reason = _why_not(office, book, trip)
        if reason:
            raise Refusal(409, reason, "trip_not_deletable")
        record = office.record
        record.deleted_trips.append({"id": trip.id, "title": trip.title, "starts_at": write_time(trip.starts_at),
                                     "deleted_at": write_time(book.now), "deleted_by": organiser.name})
        del record.trips[trip.id]
        record.meal_plans.pop(trip.id, None)
        record.ledgers.pop(trip.id, None)
        for key in [key for key in record.old_waiting_positions if key.startswith(f"{trip.id}:")]:
            del record.old_waiting_positions[key]
        office._did(book, organiser, "deleted a trip", trip=trip)
        return {}


def listed(office, caller) -> dict:
    with office._work() as book:
        office._organiser(book, caller)
        return {"trips": [dict(one) for one in reversed(office.record.deleted_trips)]}
