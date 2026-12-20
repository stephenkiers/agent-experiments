"""Settling up a trip: what each person owes and who should pay whom. Sums only, all in whole pence.

- The trip's total is split equally between its places, so a member bringing a guest owes two
  shares. It is the total that is split, not each cost, so shares differ by at most a penny a place.
- The odd pennies go one each to the first places on the trip.
- Payments go from those who owe to those who are owed, largest first, which keeps them few:
  always fewer than the number of people involved.
- If nobody has a place there is nobody to split between: nobody owes anything and no payments
  are suggested.
"""

from __future__ import annotations

from .records import Booking, Cost


def settle(costs: list[Cost], bookings: list[Booking]) -> dict:
    """`total_pence`, `shares` (one per member who owes or paid) and `payments`."""
    total = sum(cost.amount_pence for cost in costs)
    owes = _split(total, bookings)
    paid: dict[int, int] = {}
    for cost in costs:
        paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
    shares = [
        {"member_id": member_id, "owes_pence": owes.get(member_id, 0), "paid_pence": paid.get(member_id, 0),
         "balance_pence": paid.get(member_id, 0) - owes.get(member_id, 0)}
        for member_id in sorted(owes.keys() | paid.keys())
        if owes.get(member_id) or paid.get(member_id)
    ]
    payments = _payments({share["member_id"]: share["balance_pence"] for share in shares}) if owes else []
    return {"total_pence": total, "shares": shares, "payments": payments}


def _split(total: int, bookings: list[Booking]) -> dict[int, int]:
    """What each member owes. The amounts add up to `total` exactly."""
    places = [booking.member_id for booking in bookings for _ in range(booking.seats)]
    if not places:
        return {}
    each, odd_pennies = divmod(total, len(places))
    owes: dict[int, int] = {}
    for index, member_id in enumerate(places):
        owes[member_id] = owes.get(member_id, 0) + each + (1 if index < odd_pennies else 0)
    return owes


def _payments(balances: dict[int, int]) -> list[dict]:
    """Payments that bring every balance to nothing. The balances must add up to zero."""
    debtors = _largest_first({member: -balance for member, balance in balances.items() if balance < 0})
    creditors = _largest_first({member: balance for member, balance in balances.items() if balance > 0})
    payments = []
    while debtors and creditors:
        debtor, creditor = debtors[0], creditors[0]
        sum_paid = min(debtor[1], creditor[1])
        payments.append({"from": debtor[0], "to": creditor[0], "amount_pence": sum_paid})
        for queue in (debtors, creditors):
            queue[0][1] -= sum_paid
            if not queue[0][1]:
                queue.pop(0)
    return payments


def _largest_first(amounts: dict[int, int]) -> list[list[int]]:
    return [list(item) for item in sorted(amounts.items(), key=lambda item: (-item[1], item[0]))]
