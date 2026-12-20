"""The club's rules for trip costs: who shares them, who may record them, and settling up.

- A cost is shared by the people who went, one share a head; a guest's share is paid by the host.
- Someone who dropped out in the late window still shares, unless `late_dropout_pays` is off.
- A member records only what they paid themselves, and changes only their own entries.
- Settling keeps the figures as they stand; the costs cannot change until a reopen.
"""

from __future__ import annotations

import importlib
from datetime import datetime
from typing import Callable

from . import checks
from . import notices as tell
from .clock import write_time
from .money import read_amount, write_amount
from .notices import Notice
from .records import Booking, ClubRecord, Cost, Member, Trip
from .refusals import Refusal, bad_request, not_found
from .settings import ClubSettings, StartupProblem


def load_part(module_name: str, function: str) -> Callable:
    """The function of a replaceable part, such as the planner; a bad module stops the start."""
    try:
        module = importlib.import_module(module_name)
    except Exception:
        raise StartupProblem(f"The module {module_name} could not be loaded.")
    found = getattr(module, function, None)
    if not callable(found):
        raise StartupProblem(f"The module {module_name} has no {function} function.")
    return found


class TripCosts:
    def __init__(self, record: ClubRecord, settings: ClubSettings, split: Callable, plan: Callable):
        self.record = record
        self.settings = settings
        self.split = split
        self.plan = plan

    # ----- who shares ---------------------------------------------------------------------------

    def sharers(self, trip: Trip) -> list[Booking]:
        """The bookings that share the costs, in sign-up order."""
        sharing = {booking.member_id: booking for booking in trip.going}
        if self.settings.late_dropout_pays:
            for booking in trip.late_dropouts:
                sharing.setdefault(booking.member_id, booking)
        return sorted(sharing.values(), key=lambda booking: booking.order)

    def _went(self, trip: Trip, member_id: int) -> bool:
        if trip.settlement:  # as it stood when settled
            return member_id in trip.settlement["sharers"]
        return any(booking.member_id == member_id for booking in self.sharers(trip))

    def _refuse_outsiders(self, trip: Trip, asker: Member) -> None:
        if not asker.organiser and not self._went(trip, asker.id):
            raise Refusal(403, "Only people on this trip can see or change its costs.", "not_on_trip")

    # ----- the costs ----------------------------------------------------------------------------

    def listing(self, trip: Trip, asker: Member) -> dict:
        self._refuse_outsiders(trip, asker)
        return {"total_pence": sum(cost.amount_pence for cost in trip.costs),
                "costs": [cost.to_dict() for cost in trip.costs]}

    def add(self, trip: Trip, asker: Member, body: dict, now: datetime) -> Cost:
        self._refuse_outsiders(trip, asker)
        self._refuse_if_settled(trip)
        paid_by = self._payer(asker, body)
        cost = Cost(
            id=trip.next_cost_id(),
            description=self._description(body, required=True),
            amount_pence=read_amount(body.get("amount"), self.settings.currency_symbol),
            paid_by=asker.id if paid_by is None else paid_by,
        )
        trip.costs.append(cost)
        self._keep(trip, asker, now, "added", cost.id, None, cost.to_dict())
        return cost

    def change(self, trip: Trip, asker: Member, cost_id: int, body: dict, now: datetime) -> None:
        cost = self._own_cost(trip, asker, cost_id)
        description = self._description(body, required=False)
        amount = body.get("amount")
        amount_pence = None if amount is None else read_amount(amount, self.settings.currency_symbol)
        paid_by = self._payer(asker, body)
        before = cost.to_dict()
        cost.description = cost.description if description is None else description
        cost.amount_pence = cost.amount_pence if amount_pence is None else amount_pence
        cost.paid_by = cost.paid_by if paid_by is None else paid_by
        if cost.to_dict() != before:
            self._keep(trip, asker, now, "changed", cost.id, before, cost.to_dict())

    def delete(self, trip: Trip, asker: Member, cost_id: int, now: datetime) -> None:
        cost = self._own_cost(trip, asker, cost_id)
        trip.costs.remove(cost)
        self._keep(trip, asker, now, "deleted", cost.id, cost.to_dict(), None)

    def _own_cost(self, trip: Trip, asker: Member, cost_id: int) -> Cost:
        """The cost, if the asker may change it now."""
        self._refuse_outsiders(trip, asker)
        self._refuse_if_settled(trip)
        cost = next((cost for cost in trip.costs if cost.id == cost_id), None)
        if cost is None:
            raise not_found("cost")
        if not asker.organiser and cost.paid_by != asker.id:
            raise Refusal(403, "You can only change or delete costs you paid yourself.", "not_your_cost")
        return cost

    def _payer(self, asker: Member, body: dict) -> int | None:
        paid_by = checks.whole_number(body, "paid_by", "member who paid", required=False)
        if paid_by is None or paid_by == asker.id:
            return paid_by
        if not asker.organiser:
            raise Refusal(403, "You can only record what you paid yourself.", "not_your_payment")
        if self.record.member(paid_by) is None:
            raise bad_request("We could not find the member who paid.", "paid_by_bad")
        return paid_by

    def _description(self, body: dict, required: bool) -> str | None:
        description = checks.text(body, "description", "description", required)
        if description is not None and not description:
            raise bad_request("Please say what the cost was for.", "description_required")
        return description

    def _keep(self, trip: Trip, by: Member, now: datetime, action: str, cost_id: int,
              before: dict | None, after: dict | None) -> None:
        trip.cost_history.append({"at": write_time(now), "by": by.email, "action": action,
                                  "cost_id": cost_id, "before": before, "after": after})

    def _refuse_if_settled(self, trip: Trip) -> None:
        if trip.settlement:
            raise Refusal(409, "This trip has been settled, so its costs can no longer change. "
                               "An organiser can reopen it.", "trip_settled")

    # ----- settling up --------------------------------------------------------------------------

    def settlement(self, trip: Trip, asker: Member) -> dict:
        """An organiser sees it all; anyone else who went sees only their own part."""
        self._refuse_outsiders(trip, asker)
        figures = trip.settlement or self._work_out(trip)
        shares, payments = figures["shares"], figures["payments"]
        if not asker.organiser:
            shares = [share for share in shares if share["member_id"] == asker.id]
            payments = [p for p in payments if asker.id in (p["from"], p["to"])]
        return {"total_pence": figures["total_pence"], "shares": shares, "payments": payments}

    def _work_out(self, trip: Trip) -> dict:
        sharers = self.sharers(trip)
        heads = [booking.member_id for booking in sharers for _ in range(booking.seats)]
        owes = {member_id: 0 for member_id in heads}
        paid: dict[int, int] = {}
        for cost in trip.costs:
            paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
            if heads:
                for member_id, share in zip(heads, self._divide(cost.amount_pence, heads)):
                    owes[member_id] += share
        shares = [{"member_id": member_id, "owes_pence": owes.get(member_id, 0),
                   "paid_pence": paid.get(member_id, 0),
                   "balance_pence": paid.get(member_id, 0) - owes.get(member_id, 0)}
                  for member_id in dict.fromkeys([*owes, *paid])
                  if owes.get(member_id) or paid.get(member_id)]
        balances = [{"member_id": s["member_id"], "balance_pence": s["balance_pence"]} for s in shares]
        # With nobody to share the costs there is nobody to pay them back.
        payments = self.plan(balances) if heads and balances else []
        return {"total_pence": sum(paid.values()), "shares": shares, "payments": payments,
                "sharers": [booking.member_id for booking in sharers]}

    def _divide(self, amount_pence: int, heads: list[int]) -> list[int]:
        shares = self.split(amount_pence, list(heads))
        if len(shares) != len(heads) or sum(shares) != amount_pence:
            raise ValueError("The cost splitter's shares do not add up to the cost.")
        return shares

    def settle(self, trip: Trip, now: datetime, notices: list[Notice]) -> bool:
        """Keep the figures and tell each person who owes. False if it was already settled."""
        if trip.settlement:
            return False
        if not trip.has_started(now):
            raise Refusal(409, "This trip has not started yet, so it cannot be settled.", "trip_not_started")
        if trip.costs and not self.sharers(trip):
            raise Refusal(409, "Nobody went on this trip, so there is no one to share the costs.",
                          "nobody_to_share")
        trip.settlement = self._work_out(trip)
        self._tell_those_who_owe(trip, notices)
        return True

    def reopen(self, trip: Trip) -> bool:
        if not trip.settlement:
            return False
        trip.settlement = None
        return True

    def _tell_those_who_owe(self, trip: Trip, notices: list[Notice]) -> None:
        owed: dict[int, list[dict]] = {}
        for payment in trip.settlement["payments"]:
            owed.setdefault(payment["from"], []).append(payment)
        symbol = self.settings.currency_symbol
        for member_id, payments in owed.items():
            total = sum(payment["amount_pence"] for payment in payments)
            payees = [self._name(payment["to"]) for payment in payments]
            if len(payments) > 1:  # say how the total is divided between them
                payees = [f"{name} ({write_amount(p['amount_pence'], symbol)})"
                          for name, p in zip(payees, payments)]
            notices.append(Notice(tell.OWES, member_id, trip.id,
                                  {"amount": write_amount(total, symbol), "payee": " and ".join(payees)}))

    def _name(self, member_id: int) -> str:
        member = self.record.member(member_id)
        return member.name if member else "a former member"
