"""A trip's budget: what it should cost each person, and the mail when the costs pass it.

The budget is for every person going, a guest counting as one. A trip that is cancelled is counted
as the people it had when it was cancelled. The costs are every cost of the trip, however shared.
Exactly the allowed sum is not over; with nobody going, nothing is allowed.

The mail goes to the trip's contacts when the trip becomes over, and not again until the trip has
been within its budget (`Trip.over_budget_told` is set while it has been told and is still over).
A trip that is cancelled or settled is not written about, and does not count as told; one that has
started is written about like any other.
"""

from __future__ import annotations

from . import notices as tell
from .ledger import Ledger
from .money import BadAmount, parse_amount, show_amount
from .notices import Notice
from .places import TripPlaces
from .records import Trip
from .refusals import bad_request


def read_budget(body: dict) -> int | None:
    """Pence for the trip's `budget`, or None for null."""
    given = body.get("budget")
    if given is None:
        return None
    try:
        pence = parse_amount(given)
    except BadAmount as problem:
        raise bad_request(str(problem), "budget_bad")
    if pence < 1:
        raise bad_request("The budget must be more than nothing.", "budget_bad")
    return pence


def people_going(trip: Trip) -> int:
    going = trip.going
    if trip.cancelled and trip.booked_at_cancel is not None:
        going = trip.booked_at_cancel[0]
    return sum(booking.seats for booking in going)


def spent(ledger: Ledger | None) -> int:
    return sum(cost.amount_pence for cost in ledger.costs) if ledger is not None else 0


def allowed(trip: Trip) -> int | None:
    return None if trip.budget_pence is None else trip.budget_pence * people_going(trip)


def over_pence(trip: Trip, ledger: Ledger | None) -> int | None:
    """How far the costs are over what is allowed: 0 when not, None when the trip has no budget."""
    limit = allowed(trip)
    return None if limit is None else max(0, spent(ledger) - limit)


def budget_figures(trip: Trip, ledger: Ledger | None) -> dict | None:
    limit = allowed(trip)
    if limit is None:
        return None
    return {"per_person_pence": trip.budget_pence, "people": people_going(trip),
            "allowed_pence": limit, "left_pence": limit - spent(ledger)}


def watch_budgets(places: TripPlaces) -> None:
    for trip in places.record.trips.values():
        ledger = places.record.ledgers.get(trip.id)
        if not over_pence(trip, ledger):
            trip.over_budget_told = False
            continue
        if trip.cancelled or (ledger is not None and ledger.settled is not None) or trip.over_budget_told:
            continue
        trip.over_budget_told = True
        symbol = places.settings.currency_symbol
        places.notices.append(Notice(tell.OVER_BUDGET, trip_id=trip.id, to_contacts=True, details={
            "spent": show_amount(spent(ledger), symbol), "planned": show_amount(allowed(trip), symbol)}))
