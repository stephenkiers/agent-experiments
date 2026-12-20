"""The club's rules for trip costs: what was spent, who shares it, and settling up.

- A cost is shared by the people who went, one share per head, so a member pays for their guest.
  A member who dropped out inside the late window still shares (`late_dropout_pays`).
- A cancelled trip's costs are shared by those who had a place when it was cancelled.
- Until an organiser settles, shares follow whoever is on the trip. Settling keeps the figures as
  they stand and freezes the costs; reopening unfreezes them.
- A member records only what they paid, and changes only what they entered. Organisers may do
  anything, and only they read the history of changes.
"""

from __future__ import annotations

import sys
import traceback
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from . import checks
from . import notices as tell
from .clock import write_time
from .money import read_amount, write_amount
from .notices import Notice
from .records import ClubRecord, Cost, Member, Trip
from .refusals import Refusal, bad_request, not_found
from .settings import ClubSettings

LONGEST_DESCRIPTION = 200


@dataclass(frozen=True)
class Accounting:
    """The swappable parts; see `sharing.py`."""

    split: Callable
    plan: Callable


class TripCosts:
    """Applies the rules for one moment in time; what people must be told goes on `notices`."""

    def __init__(self, record: ClubRecord, settings: ClubSettings, accounting: Accounting,
                 now: datetime, notices: list[Notice]):
        self.record = record
        self.settings = settings
        self.accounting = accounting
        self.now = now
        self.notices = notices

    # ----- who shares --------------------------------------------------------------------------

    def heads(self, trip: Trip) -> dict[int, int]:
        """Each member sharing the trip's costs and how many heads they pay for, in sign-up order."""
        if trip.settlement is not None:
            return {member_id: heads for member_id, heads in trip.settlement["sharers"]}
        if trip.held_when_cancelled is not None:
            heads = dict(trip.held_when_cancelled)
        else:
            heads = {booking.member_id: booking.seats for booking in trip.going}
        if self.settings.late_dropout_pays:
            for member_id, seats in trip.late_dropouts.items():
                heads[member_id] = max(seats, heads.get(member_id, 0))
        order = {member_id: position for position, member_id in enumerate(trip.signup_order)}
        return {member_id: heads[member_id]
                for member_id in sorted(heads, key=lambda member_id: order.get(member_id, len(order)))}

    def _require_part_in(self, trip: Trip, asker: Member) -> None:
        if not asker.organiser and asker.id not in self.heads(trip):
            raise Refusal(403, "Only the people who went on this trip can see or add its costs.",
                          "not_on_trip")

    # ----- recording costs ---------------------------------------------------------------------

    def add(self, trip: Trip, asker: Member, body: dict) -> dict:
        self._require_part_in(trip, asker)
        self._require_open(trip)
        description = self._description(body, required=True)
        amount = read_amount(body.get("amount"), self.settings.currency_symbol)
        payer = self._payer(trip, asker, body)
        cost = Cost(trip.last_cost_id + 1, description, amount,
                    asker.id if payer is None else payer, asker.id)
        trip.last_cost_id = cost.id
        trip.costs.append(cost)
        self._remember(trip, asker, "added", cost.id, None, cost.figures())
        return {"id": cost.id}

    def change(self, trip: Trip, cost_id: int, asker: Member, body: dict) -> None:
        cost = self._own_cost(trip, cost_id, asker)
        description = self._description(body, required=False)
        amount = None
        if body.get("amount") is not None:
            amount = read_amount(body["amount"], self.settings.currency_symbol)
        payer = self._payer(trip, asker, body, current=cost.paid_by)
        before = cost.figures()
        cost.description = description or cost.description
        cost.amount_pence = amount or cost.amount_pence
        cost.paid_by = cost.paid_by if payer is None else payer
        if cost.figures() != before:
            self._remember(trip, asker, "changed", cost.id, before, cost.figures())

    def delete(self, trip: Trip, cost_id: int, asker: Member) -> None:
        cost = self._own_cost(trip, cost_id, asker)
        trip.costs.remove(cost)
        self._remember(trip, asker, "deleted", cost.id, cost.figures(), None)

    def listing(self, trip: Trip, asker: Member) -> dict:
        self._require_part_in(trip, asker)
        costs = [{"id": cost.id, **cost.figures()} for cost in trip.costs]
        return {"total_pence": sum(cost.amount_pence for cost in trip.costs), "costs": costs,
                "settled": trip.settlement is not None,
                "names": self._names(cost.paid_by for cost in trip.costs)}

    def _own_cost(self, trip: Trip, cost_id: int, asker: Member) -> Cost:
        self._require_part_in(trip, asker)
        cost = trip.cost(cost_id)
        if cost is None:
            raise not_found("cost")
        if not asker.organiser and cost.entered_by != asker.id:
            raise Refusal(403, "You can only change or delete costs you entered yourself.", "not_your_cost")
        self._require_open(trip)
        return cost

    def _require_open(self, trip: Trip) -> None:
        if trip.settlement is not None:
            raise Refusal(409, "The accounts for this trip are settled. An organiser can reopen them.",
                          "accounts_settled")

    def _description(self, body: dict, required: bool) -> str | None:
        description = checks.text(body, "description", "description", required)
        if description is None:
            return None
        if not description or len(description) > LONGEST_DESCRIPTION:
            raise bad_request(f"Please describe the cost in 1 to {LONGEST_DESCRIPTION} characters.",
                              "description_bad")
        return description

    def _payer(self, trip: Trip, asker: Member, body: dict, current: int | None = None) -> int | None:
        """The member named as having paid, or None if the request names nobody."""
        payer = body.get("paid_by")
        if payer is None:
            return None
        if isinstance(payer, bool) or not isinstance(payer, int):
            raise bad_request("Who paid must be given by their member number.", "paid_by_bad")
        if not asker.organiser and payer != asker.id:
            raise Refusal(403, "You can only record what you paid yourself.", "not_your_payment")
        member = self.record.member(payer)
        # Someone who has left the club can still be owed for a trip they went on.
        if member is None or not (member.active or payer == current or payer in self.heads(trip)):
            raise bad_request("We could not find the member who paid.", "paid_by_unknown")
        return payer

    def _remember(self, trip: Trip, by: Member, action: str, cost_id: int,
                  before: dict | None, after: dict | None) -> None:
        trip.cost_history.append({"at": write_time(self.now), "by": by.id, "by_name": by.name,
                                  "action": action, "cost_id": cost_id, "before": before, "after": after})

    # ----- working out who owes what -----------------------------------------------------------

    def figures(self, trip: Trip) -> dict:
        """Total, shares and payments: as settled, or else worked out from the trip as it stands."""
        if trip.settlement is not None:
            return trip.settlement
        heads = self.heads(trip)
        owes: dict[int, int] = {}
        paid: dict[int, int] = {}
        for cost in trip.costs:
            paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
            if heads:
                for member_id, pence in self._split(cost, heads).items():
                    owes[member_id] = owes.get(member_id, 0) + pence
        shares = []
        for member_id in dict.fromkeys([*heads, *paid]):
            owed, spent = owes.get(member_id, 0), paid.get(member_id, 0)
            if owed or spent:
                shares.append({"member_id": member_id, "owes_pence": owed, "paid_pence": spent,
                               "balance_pence": spent - owed})
        # With nobody to share them, costs are still listed but no one can be asked to pay.
        payments = self._plan({s["member_id"]: s["balance_pence"] for s in shares}) if heads else []
        return {"total_pence": sum(cost.amount_pence for cost in trip.costs), "shares": shares,
                "payments": payments, "sharers": [[member_id, count] for member_id, count in heads.items()]}

    def settlement_for(self, trip: Trip, asker: Member) -> dict:
        """Organisers see everything; a member sees their own share and the payments they are in."""
        self._require_part_in(trip, asker)
        figures = self.figures(trip)
        shares, payments = figures["shares"], figures["payments"]
        if not asker.organiser:
            shares = [share for share in shares if share["member_id"] == asker.id]
            payments = [p for p in payments if asker.id in (p["from"], p["to"])]
        mentioned = [share["member_id"] for share in shares]
        mentioned += [member_id for p in payments for member_id in (p["from"], p["to"])]
        return {"total_pence": figures["total_pence"], "shares": shares, "payments": payments,
                "settled": trip.settlement is not None, "names": self._names(mentioned)}

    def _split(self, cost: Cost, heads: dict[int, int]) -> dict[int, int]:
        people = []
        for member_id, count in heads.items():
            member = self.record.member(member_id)
            people.append({"member_id": member_id, "name": member.name if member else "",
                           "email": member.email if member else "", "heads": count})
        try:
            shares = dict(self.accounting.split(cost.figures(), people))
            sound = (set(shares) <= set(heads) and sum(shares.values()) == cost.amount_pence
                     and all(type(pence) is int and pence >= 0 for pence in shares.values()))
        except Exception:
            traceback.print_exc(file=sys.stderr)
            sound = False
        if not sound:
            raise _cannot_work_out("cost splitter")
        return shares

    def _plan(self, balances: dict[int, int]) -> list[dict]:
        people = {member.id: {"name": member.name, "email": member.email, "organiser": member.organiser}
                  for member in self.record.members.values()
                  if member.id in balances or (member.organiser and member.active)}
        try:
            payments = [{"from": p["from"], "to": p["to"], "amount_pence": p["amount_pence"]}
                        for p in self.accounting.plan(dict(balances), people)]
            left = dict(balances)
            sound = True
            for p in payments:
                amount = p["amount_pence"]
                sound &= (type(amount) is int and amount > 0 and p["from"] != p["to"]
                          and p["from"] in people and p["to"] in people)
                left[p["from"]] = left.get(p["from"], 0) + amount
                left[p["to"]] = left.get(p["to"], 0) - amount
            sound &= not any(left.values())
        except Exception:
            traceback.print_exc(file=sys.stderr)
            sound = False
        if not sound:
            raise _cannot_work_out("settlement planner")
        return payments

    def _names(self, member_ids) -> dict[str, str]:
        """So that a member number in a reply can be shown as a person."""
        members = (self.record.member(member_id) for member_id in member_ids)
        return {str(member.id): member.short_name for member in members if member}

    # ----- settling and reopening --------------------------------------------------------------

    def settle(self, trip: Trip) -> bool:
        """Freeze the figures and tell those who owe. False if the trip was already settled."""
        if trip.settlement is not None:
            return False
        if not (trip.cancelled or trip.has_started(self.now)):
            raise Refusal(409, "The accounts can be settled once the trip has started.", "trip_not_started")
        figures = self.figures(trip)
        if trip.costs and not figures["sharers"]:
            raise Refusal(409, "Nobody went on this trip, so there is nobody to share its costs.",
                          "nobody_to_share")
        trip.settlement = figures
        self._tell_those_who_pay(trip, figures["payments"])
        return True

    def reopen(self, trip: Trip) -> bool:
        if trip.settlement is None:
            return False
        trip.settlement = None
        return True

    def _tell_those_who_pay(self, trip: Trip, payments: list[dict]) -> None:
        """One mail to each person whose instructions are new or differ from the last they had."""
        now_to_pay: dict[int, list] = {}
        for p in sorted(payments, key=lambda p: (p["from"], p["to"])):
            now_to_pay.setdefault(p["from"], []).append([p["to"], p["amount_pence"]])
        for member_id in dict.fromkeys([*now_to_pay, *trip.told_to_pay]):
            wanted = now_to_pay.get(member_id, [])
            told = trip.told_to_pay.get(member_id, [])
            if wanted == told:
                continue
            kind = tell.SETTLE_NOTHING if not wanted else tell.SETTLE_AGAIN if told else tell.SETTLE_UP
            self.notices.append(Notice(kind, member_id, trip.id, self._payment_fields(wanted)))
        trip.told_to_pay = now_to_pay

    def _payment_fields(self, wanted: list) -> dict:
        symbol = self.settings.currency_symbol
        lines = []
        for payee_id, pence in wanted:
            payee = self.record.member(payee_id)
            lines.append(f"- {write_amount(pence, symbol)} to {payee.name if payee else 'a former member'}")
        return {"amount": write_amount(sum(pence for _, pence in wanted), symbol), "payments": "\n".join(lines)}


def _cannot_work_out(part: str) -> Refusal:
    return Refusal(409, f"The costs could not be worked out. Please tell whoever looks after the "
                        f"club's server that the {part} is not working.", "cannot_work_out")
