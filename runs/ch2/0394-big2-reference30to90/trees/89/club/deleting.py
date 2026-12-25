"""Deleting a trip made by mistake: it goes for good, and only a line in the list of deleted trips is kept.

`refusal_to_delete` says whether it may be done; `delete_trip` does it. Nobody is mailed.
"""

from __future__ import annotations

from datetime import datetime

from .clock import write_time
from .records import ClubRecord, Member, Trip
from .refusals import Refusal


def refusal_to_delete(record: ClubRecord, trip: Trip, now: datetime) -> Refusal | None:
    """Why the trip cannot be deleted, or None."""
    if not trip.cancelled:
        if trip.going or trip.waiting:
            return Refusal(409, "Somebody is going or waiting on this trip, so it cannot be deleted. "
                                "Cancel it first.", "delete_booked")
    ledger = record.ledgers.get(trip.id)
    if ledger is not None:
        if ledger.settled is not None:
            return Refusal(409, "The accounts of this trip are settled, so it cannot be deleted.", "delete_settled")
        if ledger.costs or ledger.deposits:
            return Refusal(409, "This trip has a cost or a deposit recorded, so it cannot be deleted.",
                           "delete_costs")
    if not trip.cancelled and trip.has_started(now):
        return Refusal(409, "This trip has started and is not cancelled, so it cannot be deleted.", "delete_started")
    return None


def delete_trip(record: ClubRecord, trip: Trip, by: Member, places) -> None:
    """Take the trip and everything kept on it away, and note it in the list of deleted trips."""
    record.deleted_trips.append({"id": trip.id, "title": trip.title, "starts_at": write_time(trip.starts_at),
                                 "deleted_at": write_time(places.now), "deleted_by": by.shown_name})
    del record.trips[trip.id]
    record.meal_plans.pop(trip.id, None)
    record.ledgers.pop(trip.id, None)
    prefix = f"{trip.id}:"
    for key in [key for key in record.old_waiting_positions if key.startswith(prefix)]:
        del record.old_waiting_positions[key]
    places.notices[:] = [notice for notice in places.notices if notice.trip_id != trip.id]
