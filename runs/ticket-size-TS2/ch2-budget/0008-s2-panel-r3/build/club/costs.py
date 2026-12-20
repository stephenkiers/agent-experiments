"""The club's rules for trip money: recording costs, who shares them, settling and who sees what.

- Everyone who went shares every cost; a guest is one more head, paid for by their host.
- "Went" means having a place, or having given one up late (`late_dropout_pays`) or after the trip
  was cancelled. The waiting list and unanswered offers do not count.
- Each cost is divided on its own. An organiser settles a started trip, which freezes its figures;
  reopening lets them be corrected. People who owe are mailed once.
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
from .refusals import Refusal, bad_request, not_found
from .settings import ClubSettings
from .splitting import Head

LONGEST_DESCRIPTION = 200


@dataclass(frozen=True)
class MoneyRules:
    """The two swappable parts."""

    split: Callable[[int, list[Head]], list[int]]
    plan: Callable[[dict[int, int]], list[tuple[int, int, int]]]


class TripMoney:
    """Applies the money rules for one moment in time; mail to send goes on `notices`."""

    def __init__(self, record: ClubRecord, settings: ClubSettings, rules: MoneyRules, now: datetime,
                 notices: list[Notice]):
        self.record = record
        self.settings = settings
        self.rules = rules
        self.now = now
        self.notices = notices

    # ----- who shares -----------------------------------------------------------------------------

    def heads(self, trip: Trip) -> list[Head]:
        bookings = {leaver.booking.member_id: leaver.booking for leaver in trip.leavers
                    if self._leaver_pays(leaver)}
        bookings.update({booking.member_id: booking for booking in trip.going})
        heads = []
        for booking in sorted(bookings.values(), key=lambda item: item.order):
            heads.append(Head(booking.member_id))
            if booking.guest_name:
                heads.append(Head(booking.member_id, is_guest=True))
        return heads

    def _leaver_pays(self, leaver) -> bool:
        return leaver.after_cancel or self.settings.late_dropout_pays

    # ----- who may do what ------------------------------------------------------------------------

    def _went(self, trip: Trip, member_id: int) -> bool:
        if any(head.member_id == member_id for head in self.heads(trip)):
            return True
        shares = trip.settlement["shares"] if trip.settlement else []
        return any(share["member_id"] == member_id and share["owes_pence"] for share in shares)

    def _sees_all_costs(self, trip: Trip, viewer: Member) -> bool:
        """True for organisers and those who went; False for someone only owed money."""
        if viewer.organiser or self._went(trip, viewer.id):
            return True
        owed = any(cost.paid_by == viewer.id for cost in trip.costs)
        if owed and trip.waiting_position(viewer.id) is None:
            return False
        raise _not_on_trip()

    def _may_record(self, trip: Trip, member: Member) -> None:
        if not member.organiser and not self._went(trip, member.id):
            raise _not_on_trip()
        if trip.settlement:
            raise Refusal(409, "This trip has been settled, so its costs can no longer change. "
                               "An organiser can reopen it.", "trip_settled")

    def _own_cost(self, trip: Trip, member: Member, cost_id: int) -> Cost:
        cost = next((item for item in trip.costs if item.id == cost_id), None)
        if cost is None:
            raise not_found("cost")
        if not member.organiser and cost.paid_by != member.id:
            raise Refusal(403, "You can only change or delete your own costs.", "not_your_cost")
        return cost

    # ----- recording costs ------------------------------------------------------------------------

    def add(self, trip: Trip, member: Member, body: dict) -> dict:
        self._may_record(trip, member)
        description = self._description(body, required=True)
        amount = read_amount(body.get("amount"), self.settings.currency_symbol)
        paid_by = self._payer(member, body)
        cost = Cost(trip.next_cost_id, description, amount, member.id if paid_by is None else paid_by)
        trip.next_cost_id += 1
        trip.costs.append(cost)
        self._remember(trip, member, "added", cost.id, None, cost.figures())
        return {"id": cost.id}

    def change(self, trip: Trip, member: Member, cost_id: int, body: dict) -> dict:
        self._may_record(trip, member)
        cost = self._own_cost(trip, member, cost_id)
        description = self._description(body, required=False)
        amount = None
        if "amount" in body:
            amount = read_amount(body["amount"], self.settings.currency_symbol)
        paid_by = self._payer(member, body)
        before = cost.figures()
        cost.description = cost.description if description is None else description
        cost.amount_pence = cost.amount_pence if amount is None else amount
        cost.paid_by = cost.paid_by if paid_by is None else paid_by
        if cost.figures() != before:
            self._remember(trip, member, "changed", cost.id, before, cost.figures())
        return {}

    def delete(self, trip: Trip, member: Member, cost_id: int) -> dict:
        self._may_record(trip, member)
        cost = self._own_cost(trip, member, cost_id)
        trip.costs.remove(cost)
        self._remember(trip, member, "deleted", cost.id, cost.figures(), None)
        return {}

    def _description(self, body: dict, required: bool) -> str | None:
        description = checks.text(body, "description", "description", required)
        if description is None:
            return None
        if not description:
            raise bad_request("Please say what the money was spent on.", "description_required")
        if len(description) > LONGEST_DESCRIPTION:
            raise bad_request(f"Please keep the description under {LONGEST_DESCRIPTION} letters.",
                              "description_too_long")
        return description

    def _payer(self, member: Member, body: dict) -> int | None:
        paid_by = checks.whole_number(body, "paid_by", "member who paid", required=False)
        if paid_by is None or paid_by == member.id:
            return paid_by
        if not member.organiser:
            raise Refusal(403, "You can only record what you paid yourself.", "payer_not_you")
        if self.record.member(paid_by) is None:
            raise bad_request("The person who paid must be a member of the club.", "paid_by_unknown")
        return paid_by

    def _remember(self, trip: Trip, by: Member, action: str, cost_id: int, before: dict | None,
                  after: dict | None) -> None:
        trip.cost_history.append({"at": write_time(self.now), "by": by.id, "by_name": by.name,
                                  "action": action, "cost_id": cost_id, "before": before, "after": after})

    # ----- looking --------------------------------------------------------------------------------

    def list_costs(self, trip: Trip, viewer: Member) -> dict:
        everything = self._sees_all_costs(trip, viewer)
        costs = [cost for cost in trip.costs if everything or cost.paid_by == viewer.id]
        return {"total_pence": sum(cost.amount_pence for cost in costs), "settled": bool(trip.settlement),
                "costs": [{"id": cost.id, **cost.figures()} for cost in costs]}

    def settlement(self, trip: Trip, viewer: Member) -> dict:
        """The frozen figures once settled; until then what they would be today."""
        self._sees_all_costs(trip, viewer)
        figures = trip.settlement or self._work_out(trip)
        shares, payments = figures["shares"], figures["payments"]
        if not viewer.organiser:
            shares = [share for share in shares if share["member_id"] == viewer.id]
            payments = [payment for payment in payments if viewer.id in (payment["from"], payment["to"])]
        return {"settled": bool(trip.settlement), "total_pence": figures["total_pence"],
                "shares": shares, "payments": payments}

    def _work_out(self, trip: Trip) -> dict:
        heads = self.heads(trip)
        owes: dict[int, int] = {head.member_id: 0 for head in heads}
        paid: dict[int, int] = {}
        for cost in trip.costs:
            paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
            if heads:
                for head, share in zip(heads, self._divide(cost.amount_pence, heads)):
                    owes[head.member_id] += share
        shares = []
        for member_id in dict.fromkeys(list(owes) + list(paid)):
            owed, spent = owes.get(member_id, 0), paid.get(member_id, 0)
            if owed or spent:
                shares.append({"member_id": member_id, "owes_pence": owed, "paid_pence": spent,
                               "balance_pence": spent - owed})
        balances = {share["member_id"]: share["balance_pence"] for share in shares if share["balance_pence"]}
        # With nobody to share the costs there is nobody to pay them back.
        planned = self.rules.plan(balances) if heads and balances else []
        return {"total_pence": sum(cost.amount_pence for cost in trip.costs), "shares": shares,
                "payments": [{"from": payer, "to": payee, "amount_pence": amount}
                             for payer, payee, amount in planned]}

    def _divide(self, amount: int, heads: list[Head]) -> list[int]:
        shares = self.rules.split(amount, list(heads))
        if len(shares) != len(heads) or sum(shares) != amount or any(share < 0 for share in shares):
            raise ValueError("The cost splitter's shares do not add up to the cost.")
        return shares

    # ----- settling -------------------------------------------------------------------------------

    def settle(self, trip: Trip) -> bool:
        """Freeze the figures and tell who owes. False if it was already settled."""
        if trip.settlement:
            return False
        if not trip.has_started(self.now):
            raise Refusal(409, "A trip can only be settled once it has started.", "trip_not_started")
        if trip.costs and not self.heads(trip):
            raise Refusal(409, "Nobody went on this trip, so there is nobody to share its costs.",
                          "nobody_to_share")
        trip.settlement = {"settled_at": write_time(self.now), **self._work_out(trip)}
        if not trip.money_told and trip.settlement["payments"]:
            trip.money_told = True
            self._tell_who_owes(trip, trip.settlement["payments"])
        return True

    def reopen(self, trip: Trip) -> bool:
        if not trip.settlement:
            return False
        trip.settlement = None
        return True

    def _tell_who_owes(self, trip: Trip, payments: list[dict]) -> None:
        symbol = self.settings.currency_symbol
        by_payer: dict[int, list[dict]] = {}
        for payment in payments:
            by_payer.setdefault(payment["from"], []).append(payment)
        for payer, mine in by_payer.items():
            lines = [f"{money_text(payment['amount_pence'], symbol)} to {self._name(payment['to'])}"
                     for payment in mine]
            total = sum(payment["amount_pence"] for payment in mine)
            self.notices.append(Notice(tell.OWES, payer, trip.id,
                                       {"amount": money_text(total, symbol), "payments": "\n".join(lines)}))

    def _name(self, member_id: int) -> str:
        member = self.record.member(member_id)
        return member.name if member else "a former member"


def _not_on_trip() -> Refusal:
    return Refusal(403, "Only people who are on this trip can see or record its costs.", "not_on_trip")
