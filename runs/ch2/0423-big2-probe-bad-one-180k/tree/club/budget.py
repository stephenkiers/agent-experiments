"""A trip's budget: what each person should cost, what that allows, and whether the costs are over it."""

from __future__ import annotations


def spent(ledger) -> int:
    return sum(cost.amount_pence for cost in ledger.costs) if ledger is not None else 0


def allowed(trip) -> int | None:
    """What the budget allows for everybody going, guests included; None when the trip has no budget."""
    if trip.budget_pence is None:
        return None
    return trip.budget_pence * trip.people_going()


def figures(trip, ledger) -> dict | None:
    """The `budget` of a trip's costs: None when it has no budget."""
    room = allowed(trip)
    if room is None:
        return None
    return {"per_person_pence": trip.budget_pence, "people": trip.people_going(),
            "allowed_pence": room, "left_pence": room - spent(ledger)}


def over_by(trip, ledger) -> int | None:
    """How far the costs are above what is allowed, 0 when they are not, None without a budget."""
    room = allowed(trip)
    if room is None:
        return None
    return max(0, spent(ledger) - room)
