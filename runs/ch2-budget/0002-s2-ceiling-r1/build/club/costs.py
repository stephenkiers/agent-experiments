"""The club's rules for trip costs: who may record what, who shares, and settling up.

- A cost is shared by everyone with a place, a guest counting as one more head placed right after
  their host. Each cost is divided on its own.
- Someone who drops out inside the late window still shares (`late_dropout_pays`).
- A member on the trip records only what they paid themselves and changes only their own entries.
- Once the trip has started an organiser may settle it: the figures are kept as they stand, the
  costs are frozen and those who owe are told. Reopening undoes the freeze.
"""

from __future__ import annotations

import copy
import sys
from typing import Callable

from . import checks, notices as tell
from .clock import write_time
from .money import read_amount, write_amount
from .notices import Notice
from .places import TripPlaces
from .records import Booking, Cost, Member, Trip
from .refusals import Refusal, bad_request, not_found

ADDED = "added"
CHANGED = "changed"
DELETED = "deleted"


class TripCosts:
    """Applies the cost rules for one moment in time, on the same records and notices as `places`."""

    def __init__(self, places: TripPlaces, splitter: Callable, planner: Callable):
        self.record = places.record
        self.settings = places.settings
        self.now = places.now
        self.notices = places.notices
        self.splitter = splitter
        self.planner = planner

    # ----- who is on the trip ------------------------------------------------------------------

    def sharers(self, trip: Trip) -> list[Booking]:
        """Everyone who shares the costs, in sign-up order."""
        sharers = list(trip.going)
        if self.settings.late_dropout_pays:
            sharers += [booking for booking in trip.late_dropouts if not trip.is_going(booking.member_id)]
        return sorted(sharers, key=lambda booking: booking.signup_order)

    def _refuse_outsiders(self, trip: Trip, member: Member) -> None:
        if member.organiser or any(booking.member_id == member.id for booking in self.sharers(trip)):
            return
        raise Refusal(403, "Only people who are on this trip can see or record its costs.", "not_on_trip")

    # ----- the costs ----------------------------------------------------------------------------

    def listing(self, trip: Trip, viewer: Member) -> dict:
        self._refuse_outsiders(trip, viewer)
        return {"total_pence": _total(trip), "costs": [cost.to_dict() for cost in trip.costs],
                "settled": trip.settlement is not None}

    def add(self, trip: Trip, asker: Member, body: dict) -> dict:
        self._refuse_outsiders(trip, asker)
        self._refuse_if_settled(trip)
        description = self._description(body, required=True)
        amount = self._amount(body, required=True)
        payer = self._payer(body, asker)
        cost = Cost(self.record.next_cost_id(), description, amount, asker.id if payer is None else payer)
        trip.costs.append(cost)
        self._remember(trip, asker, ADDED, cost.id, None, cost.to_dict())
        return {"id": cost.id}

    def change(self, trip: Trip, asker: Member, cost_id: int, body: dict) -> dict:
        cost = self._own_cost(trip, asker, cost_id)
        description = self._description(body, required=False)
        amount = self._amount(body, required=False)
        payer = self._payer(body, asker)
        before = cost.to_dict()
        if description is not None:
            cost.description = description
        if amount is not None:
            cost.amount_pence = amount
        if payer is not None:
            cost.paid_by = payer
        if cost.to_dict() != before:
            self._remember(trip, asker, CHANGED, cost.id, before, cost.to_dict())
        return {}

    def delete(self, trip: Trip, asker: Member, cost_id: int) -> dict:
        cost = self._own_cost(trip, asker, cost_id)
        trip.costs.remove(cost)
        self._remember(trip, asker, DELETED, cost.id, cost.to_dict(), None)
        return {}

    def _own_cost(self, trip: Trip, asker: Member, cost_id: int) -> Cost:
        """The cost, if the asker may change it and the trip is not settled."""
        self._refuse_outsiders(trip, asker)
        cost = next((cost for cost in trip.costs if cost.id == cost_id), None)
        if cost is None:
            raise not_found("cost")
        if not asker.organiser and cost.paid_by != asker.id:
            raise Refusal(403, "You can only change or delete costs that you paid.", "not_your_cost")
        self._refuse_if_settled(trip)
        return cost

    def _description(self, body: dict, required: bool) -> str | None:
        description = checks.text(body, "description", "description", required)
        if description == "":
            raise bad_request("Please say what the money was spent on.", "description_required")
        return description

    def _amount(self, body: dict, required: bool) -> int | None:
        value = body.get("amount")
        if value is None:
            if required:
                raise bad_request("Please give the amount.", "amount_required")
            return None
        return read_amount(value, self.settings.currency_symbol)

    def _payer(self, body: dict, asker: Member) -> int | None:
        """The member number given in `paid_by`, or None when there is none."""
        payer = body.get("paid_by")
        if payer is None:
            return None
        if isinstance(payer, bool) or not isinstance(payer, int):
            raise bad_request("The payer must be given by their member number.", "paid_by_bad")
        if payer != asker.id and not asker.organiser:
            raise Refusal(403, "You can only record money that you paid yourself.", "not_your_payment")
        if self.record.member(payer) is None:
            raise not_found("member")
        return payer

    def _refuse_if_settled(self, trip: Trip) -> None:
        if trip.settlement is not None:
            raise Refusal(409, "This trip has been settled, so its costs can no longer be changed. "
                               "An organiser can reopen it.", "trip_settled")

    def _remember(self, trip: Trip, by: Member, action: str, cost_id: int,
                  before: dict | None, after: dict | None) -> None:
        trip.cost_history.append({"at": write_time(self.now), "by": by.email, "action": action,
                                  "cost_id": cost_id, "before": before, "after": after})

    # ----- settling up --------------------------------------------------------------------------

    def settlement(self, trip: Trip, viewer: Member) -> dict:
        """The whole settlement for an organiser; a member sees only their own part."""
        self._refuse_outsiders(trip, viewer)
        figures = copy.deepcopy(trip.settlement) if trip.settlement is not None else self._work_out(trip)
        shares, payments = figures["shares"], figures["payments"]
        if not viewer.organiser:
            shares = [share for share in shares if share["member_id"] == viewer.id]
            payments = [p for p in payments if viewer.id in (p["from"], p["to"])]
        return {"total_pence": figures["total_pence"], "shares": shares, "payments": payments}

    def settle(self, trip: Trip) -> bool:
        """Freeze the costs and tell those who owe. False when it was settled already."""
        if trip.settlement is not None:
            return False
        if not trip.has_started(self.now):
            raise Refusal(409, "A trip can only be settled once it has started.", "trip_not_started")
        if trip.costs and not self.sharers(trip):
            raise Refusal(409, "Nobody is on this trip to share its costs, so it cannot be settled.",
                          "nobody_to_share")
        trip.settlement = self._work_out(trip)
        self._tell_those_who_owe(trip, trip.settlement["payments"])
        return True

    def reopen(self, trip: Trip) -> bool:
        if trip.settlement is None:
            return False
        trip.settlement = None
        return True

    def _work_out(self, trip: Trip) -> dict:
        heads = [booking.member_id for booking in self.sharers(trip) for _ in range(booking.seats)]
        owes = dict.fromkeys(heads, 0)
        paid: dict[int, int] = {}
        for cost in trip.costs:
            paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
            if heads:
                for member_id, share in zip(heads, self._split(cost.amount_pence, heads)):
                    owes[member_id] += share
        shares = []
        for member_id in dict.fromkeys(heads + sorted(paid)):
            owed, spent = owes.get(member_id, 0), paid.get(member_id, 0)
            if owed or spent:
                shares.append({"member_id": member_id, "owes_pence": owed, "paid_pence": spent,
                               "balance_pence": spent - owed})
        payments = []
        if heads and trip.costs:  # with nobody to share there is nobody to pay
            payments = self._plan([{"member_id": share["member_id"], "balance_pence": share["balance_pence"]}
                                   for share in shares if share["balance_pence"]])
        return {"total_pence": _total(trip), "shares": shares, "payments": payments}

    def _split(self, amount: int, heads: list[int]) -> list[int]:
        try:
            shares = list(self.splitter(amount, list(heads)))
            if len(shares) != len(heads) or sum(shares) != amount or any(type(s) is not int for s in shares):
                raise ValueError(f"shares {shares} do not add up to {amount} over {len(heads)} heads")
        except Exception as problem:
            raise _rule_failed("dividing the costs", problem)
        return shares

    def _plan(self, balances: list[dict]) -> list[dict]:
        if not balances:
            return []
        try:
            return [{key: int(payment[key]) for key in ("from", "to", "amount_pence")}
                    for payment in self.planner(balances)]
        except Exception as problem:
            raise _rule_failed("working out who pays whom", problem)

    def _tell_those_who_owe(self, trip: Trip, payments: list[dict]) -> None:
        owing: dict[int, list[dict]] = {}
        for payment in payments:
            owing.setdefault(payment["from"], []).append(payment)
        for member_id, theirs in owing.items():
            amount = write_amount(sum(p["amount_pence"] for p in theirs), self.settings.currency_symbol)
            self.notices.append(Notice(tell.OWES, member_id, trip.id,
                                       {"amount": amount, "payee": self._payees(theirs)}))

    def _payees(self, payments: list[dict]) -> str:
        """'Ann Lee', or 'Ann Lee (£4.00) and Bo Day (£2.50)' when the money is split."""
        names = []
        for payment in payments:
            member = self.record.member(payment["to"])
            name = member.name if member else "a former member"
            if len(payments) > 1:
                name += f" ({write_amount(payment['amount_pence'], self.settings.currency_symbol)})"
            names.append(name)
        return " and ".join(names)


def _total(trip: Trip) -> int:
    return sum(cost.amount_pence for cost in trip.costs)


def _rule_failed(doing: str, problem: Exception) -> Refusal:
    """A swapped-in rule misbehaved. Raised as a refusal so that other due work is still kept."""
    print(f"The rule for {doing} failed: {problem}", file=sys.stderr)
    return Refusal(500, f"Something went wrong while {doing}, so please tell an organiser.", "rule_failed")
