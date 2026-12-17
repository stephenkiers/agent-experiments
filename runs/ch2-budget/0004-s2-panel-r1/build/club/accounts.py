"""The club's rules for trip costs: who shares them, who may touch them, and settling up.

- Everyone who went shares every cost equally (see `splitting`): those with a place, their guests,
  and those who gave up a place too late (kept in `trip.late_dropouts`). Waiting is not going.
- A cost is paid by a member, who need not have gone. Balances are paid off directly between members
  (see `planning`).
- An organiser settles a trip once it has started. That fixes the figures until it is reopened.
- Every add, change and delete of a cost is kept in the trip's history.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from . import checks
from . import notices as tell
from .clock import write_time
from .money import money_text, read_amount
from .notices import Notice
from .records import ClubRecord, Cost, Member, Trip
from .refusals import Refusal, bad_request, not_found, organisers_only
from .settings import ClubSettings

LONGEST_DESCRIPTION = 200


def heads_sharing(trip: Trip) -> list[dict]:
    """One head for each share, in sign-up order, a guest right after their member."""
    people: dict[int, tuple[int, bool]] = {
        late.member_id: (late.signup, late.guest) for late in trip.late_dropouts}
    for booking in trip.going:
        _, late_guest = people.get(booking.member_id, (0, False))
        people[booking.member_id] = (booking.signup, bool(booking.guest_name) or late_guest)
    heads = []
    for member_id, (_, guest) in sorted(people.items(), key=lambda item: (item[1][0], item[0])):
        heads.append({"member_id": member_id, "guest": False})
        if guest:
            heads.append({"member_id": member_id, "guest": True})
    return heads


@dataclass
class Accounts:
    """Applies the rules for one moment in time; what people must be told goes on `notices`."""

    record: ClubRecord
    settings: ClubSettings
    split: Callable
    plan: Callable
    now: datetime
    notices: list[Notice]

    # ----- who may see and touch -----------------------------------------------------------------

    def went(self, trip: Trip, member_id: int) -> bool:
        if trip.settlement is not None:
            return member_id in trip.settlement["sharers"]
        return any(head["member_id"] == member_id for head in heads_sharing(trip))

    def _refuse_outsiders(self, trip: Trip, viewer: Member) -> None:
        if not viewer.organiser and not self.went(trip, viewer.id):
            raise Refusal(403, "Only people who went on this trip can see its costs.", "not_on_trip")

    def _refuse_if_settled(self, trip: Trip) -> None:
        if trip.settlement is not None:
            raise Refusal(409, "The accounts for this trip are settled, so its costs cannot be changed. "
                               "An organiser can reopen them.", "trip_settled")

    def _own_cost(self, trip: Trip, viewer: Member, cost_id: int) -> Cost:
        """Organisers may change anything; a member only what they entered and paid themselves."""
        cost = next((cost for cost in trip.costs if cost.id == cost_id), None)
        if cost is None:
            raise not_found("cost")
        if not viewer.organiser and not (cost.entered_by == viewer.id == cost.paid_by):
            raise Refusal(403, "You can only change or delete costs you entered yourself.", "not_your_cost")
        return cost

    # ----- costs ---------------------------------------------------------------------------------

    def list_costs(self, trip: Trip, viewer: Member) -> dict:
        self._refuse_outsiders(trip, viewer)
        return {"total_pence": _total(trip), "settled": trip.settlement is not None,
                "costs": [cost.public() for cost in trip.costs]}

    def add_cost(self, trip: Trip, viewer: Member, body: dict) -> int:
        self._refuse_outsiders(trip, viewer)
        self._refuse_if_settled(trip)
        description = self._description(body)
        amount = read_amount(body.get("amount"), self.settings.currency_symbol)
        paid_by = self._payer(viewer, body)
        trip.last_cost_id += 1
        cost = Cost(trip.last_cost_id, description, amount,
                    viewer.id if paid_by is None else paid_by, viewer.id)
        trip.costs.append(cost)
        self._keep_history(trip, viewer, "added", cost.id, None, cost.public())
        return cost.id

    def change_cost(self, trip: Trip, viewer: Member, cost_id: int, body: dict) -> None:
        self._refuse_outsiders(trip, viewer)
        self._refuse_if_settled(trip)
        cost = self._own_cost(trip, viewer, cost_id)
        description = self._description(body) if "description" in body else cost.description
        amount = (read_amount(body["amount"], self.settings.currency_symbol)
                  if "amount" in body else cost.amount_pence)
        paid_by = self._payer(viewer, body)
        before = cost.public()
        cost.description, cost.amount_pence = description, amount
        cost.paid_by = cost.paid_by if paid_by is None else paid_by
        if cost.public() != before:
            self._keep_history(trip, viewer, "changed", cost.id, before, cost.public())

    def delete_cost(self, trip: Trip, viewer: Member, cost_id: int) -> None:
        self._refuse_outsiders(trip, viewer)
        self._refuse_if_settled(trip)
        cost = self._own_cost(trip, viewer, cost_id)
        trip.costs.remove(cost)
        self._keep_history(trip, viewer, "deleted", cost.id, cost.public(), None)

    def history(self, trip: Trip, viewer: Member) -> dict:
        if not viewer.organiser:
            raise organisers_only()
        return {"history": list(trip.cost_history)}

    def _description(self, body: dict) -> str:
        description = checks.text(body, "description", "description")
        if not description:
            raise bad_request("Please say what the cost was for.", "description_required")
        if len(description) > LONGEST_DESCRIPTION:
            raise bad_request("Please keep the description short.", "description_too_long")
        return description

    def _payer(self, viewer: Member, body: dict) -> int | None:
        """Who the body says paid; None if it does not say."""
        member_id = body.get("paid_by")
        if member_id is None:
            return None
        if isinstance(member_id, bool) or not isinstance(member_id, int):
            raise bad_request("Who paid must be given by their member number.", "paid_by_bad")
        if member_id != viewer.id and not viewer.organiser:
            raise Refusal(403, "You can only record what you paid yourself. Ask an organiser to enter "
                               "what someone else paid.", "not_your_payment")
        if self.record.member(member_id) is None:
            raise bad_request("We could not find the member who paid.", "paid_by_unknown")
        return member_id

    def _keep_history(self, trip: Trip, by: Member, action: str, cost_id: int,
                      before: dict | None, after: dict | None) -> None:
        trip.cost_history.append({"at": write_time(self.now), "by": by.id, "by_name": by.name,
                                  "action": action, "cost_id": cost_id, "before": before, "after": after})

    # ----- settling up ---------------------------------------------------------------------------

    def settlement(self, trip: Trip, viewer: Member) -> dict:
        """The fixed figures if settled, otherwise how things stand. Members see only their part."""
        self._refuse_outsiders(trip, viewer)
        figures = trip.settlement or self._work_out(trip)
        shares, payments = figures["shares"], figures["payments"]
        if not viewer.organiser:
            shares = [share for share in shares if share["member_id"] == viewer.id]
            payments = [p for p in payments if viewer.id in (p["from"], p["to"])]
        return {"total_pence": figures["total_pence"], "settled": trip.settlement is not None,
                "shares": shares, "payments": payments}

    def settle(self, trip: Trip) -> bool:
        """Fix the figures and tell those who owe. False if it was already settled."""
        if trip.settlement is not None:
            return False
        if not trip.has_started(self.now):
            raise Refusal(409, "A trip can only be settled once it has started.", "trip_not_started")
        figures = self._work_out(trip)
        if trip.costs and not figures["sharers"]:
            raise Refusal(409, "Nobody went on this trip, so there is nobody to share its costs.",
                          "nobody_to_share")
        trip.settlement = figures
        self._tell_of_payments(trip, figures)
        return True

    def reopen(self, trip: Trip) -> bool:
        if trip.settlement is None:
            return False
        trip.settlement = None
        return True

    def _work_out(self, trip: Trip) -> dict:
        heads = heads_sharing(trip)
        sharers = list(dict.fromkeys(head["member_id"] for head in heads))
        owes: dict[int, int] = {}
        paid: dict[int, int] = {}
        # With nobody to share them, costs are totalled but nothing is owed either way.
        for cost in trip.costs if heads else []:
            paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
            amounts = self.split(cost.amount_pence, [dict(head) for head in heads])
            if len(amounts) != len(heads) or sum(amounts) != cost.amount_pence or min(amounts) < 0:
                raise RuntimeError("The cost splitter's shares do not add up to the cost.")
            for head, amount in zip(heads, amounts):
                owes[head["member_id"]] = owes.get(head["member_id"], 0) + amount
        everyone = sharers + sorted(set(paid) - set(sharers))
        balances = {m: paid.get(m, 0) - owes.get(m, 0) for m in everyone}
        shares = [{"member_id": m, "owes_pence": owes.get(m, 0), "paid_pence": paid.get(m, 0),
                   "balance_pence": balances[m]} for m in everyone if owes.get(m) or paid.get(m)]
        return {"total_pence": _total(trip), "sharers": sharers, "shares": shares,
                "payments": self._payments(balances)}

    def _payments(self, balances: dict[int, int]) -> list[dict]:
        payments = self.plan(dict(balances))
        left = dict(balances)
        for payment in payments:
            if payment["amount_pence"] <= 0:
                raise RuntimeError("The settlement planner made a payment of nothing or less.")
            left[payment["from"]] += payment["amount_pence"]
            left[payment["to"]] -= payment["amount_pence"]
        if any(left.values()):
            raise RuntimeError("The settlement planner's payments do not square everyone up.")
        return payments

    def _tell_of_payments(self, trip: Trip, figures: dict) -> None:
        """Mail each person who owes, once. After a reopen, only those whose payments changed."""
        owing: dict[str, list] = {}
        for payment in figures["payments"]:
            owing.setdefault(str(payment["from"]), []).append([payment["to"], payment["amount_pence"]])
        for key in sorted({*owing, *trip.told}, key=int):
            payments = sorted(owing.get(key, []))
            if payments == trip.told.get(key, []):
                continue
            kind = tell.RESETTLED if key in trip.told else tell.SETTLEMENT
            trip.told[key] = payments
            self.notices.append(Notice(kind, int(key), trip.id, {"payments": self._in_words(payments)}))

    def _in_words(self, payments: list) -> str:
        if not payments:
            return "You now have nothing to pay."
        symbol = self.settings.currency_symbol
        return "\n".join(f"Please pay {money_text(amount, symbol)} to {self.record.member(to).name}."
                         for to, amount in payments)


def _total(trip: Trip) -> int:
    return sum(cost.amount_pence for cost in trip.costs)
