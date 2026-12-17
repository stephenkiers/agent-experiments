"""The club's rules for trip costs: what was spent, who shares it and who should pay whom.

- Everyone with a place shares the trip's total equally, one share per place, so a member who
  brings a guest pays two. The waiting list pays nothing.
- A cancelled trip is shared by those who had a place when it was cancelled.
- Shares are worked out afresh from the current places and costs every time they are asked for.
  Once a trip has started nobody can drop out, so they only move if a cost does.
- Money is held in whole pence. Pennies that will not divide go one per place, lowest member
  number first, so the shares always add up to the total.
"""

from __future__ import annotations

from .records import Booking, Cost, ClubRecord, Member, Trip
from .refusals import Refusal, bad_request, not_found


def sharers(trip: Trip) -> list[Booking]:
    """The bookings that share this trip's costs."""
    if trip.cancelled and trip.going_when_cancelled is not None:
        return trip.going_when_cancelled
    return trip.going


def refuse_unless_involved(trip: Trip, member: Member) -> None:
    """Costs are for the people sharing them, and for organisers."""
    if member.organiser or any(booking.member_id == member.id for booking in sharers(trip)):
        return
    raise Refusal(403, "Only people with a place on this trip, or an organiser, can see or change its costs.",
                  "not_on_trip")


def find_cost(trip: Trip, cost_id: int) -> Cost:
    for cost in trip.costs:
        if cost.id == cost_id:
            return cost
    raise not_found("cost")


def payer(record: ClubRecord, member_id: int) -> Member:
    """Who paid need not have a place: an organiser may pay for a trip they are not on."""
    member = record.member(member_id)
    if member is None or not member.active:
        raise bad_request("The person who paid must be a current member of the club.", "paid_by_unknown")
    return member


def total_pence(trip: Trip) -> int:
    return sum(cost.amount_pence for cost in trip.costs)


def settlement(trip: Trip) -> dict:
    total = total_pence(trip)
    owes = _split(total, sharers(trip))
    paid: dict[int, int] = {}
    for cost in trip.costs:
        paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
    shares = [{"member_id": member_id,
               "owes_pence": owes.get(member_id, 0),
               "paid_pence": paid.get(member_id, 0),
               "balance_pence": paid.get(member_id, 0) - owes.get(member_id, 0)}
              for member_id in sorted(owes.keys() | paid.keys())
              if owes.get(member_id) or paid.get(member_id)]
    balances = {share["member_id"]: share["balance_pence"] for share in shares}
    return {"total_pence": total, "shares": shares, "payments": _payments(balances)}


def _split(total: int, bookings: list[Booking]) -> dict[int, int]:
    """What each member owes, in pence. With nobody sharing, nobody owes anything."""
    seats = [booking.member_id for booking in sorted(bookings, key=lambda booking: booking.member_id)
             for _ in range(booking.seats)]
    if not seats:
        return {}
    each, spare = divmod(total, len(seats))
    owes: dict[int, int] = {}
    for index, member_id in enumerate(seats):
        owes[member_id] = owes.get(member_id, 0) + each + (1 if index < spare else 0)
    return owes


def _payments(balances: dict[int, int]) -> list[dict]:
    """Few, simple payments: the biggest debtor pays the one owed most, until all are square."""
    owing = {member_id: -balance for member_id, balance in balances.items() if balance < 0}
    owed = {member_id: balance for member_id, balance in balances.items() if balance > 0}
    payments = []
    while owing and owed:
        debtor = min(owing, key=lambda member_id: (-owing[member_id], member_id))
        creditor = min(owed, key=lambda member_id: (-owed[member_id], member_id))
        amount = min(owing[debtor], owed[creditor])
        payments.append({"from": debtor, "to": creditor, "amount_pence": amount})
        for left, member_id in ((owing, debtor), (owed, creditor)):
            left[member_id] -= amount
            if not left[member_id]:
                del left[member_id]
    return payments
