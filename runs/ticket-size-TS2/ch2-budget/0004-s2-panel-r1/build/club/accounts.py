"""The club's rules for a trip's money: who shares, who may record costs, and settling up.

- Everyone with a place shares every cost equally, a guest counting as one more head on their
  host. So does someone who dropped out in the late window (`late_dropout_pays`).
- If a trip is cancelled, whoever held a place shares what had already been spent.
- A member records and corrects only what they paid; an organiser anyone's.
- Until an organiser settles, the figures are worked out afresh each time. Settling fixes them,
  locks the costs and tells each person who owes. Reopening unlocks; settling again tells only
  those whose payments have changed.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from typing import Callable

from . import checks
from . import notices as tell
from .clock import write_time
from .money import money_text, read_amount
from .notices import Notice
from .records import Cost, Member, Trip
from .refusals import Refusal, bad_request, not_found
from .settings import ClubSettings

LONGEST_DESCRIPTION = 200


class TripAccounts:
    """Applies the money rules to one moment in time; what people must be told goes on `notices`."""

    def __init__(self, members: dict[int, Member], settings: ClubSettings, now: datetime,
                 notices: list[Notice], split: Callable, plan: Callable):
        self.members = members
        self.settings = settings
        self.now = now
        self.notices = notices
        self.split = split
        self.plan = plan

    # ----- who went -----------------------------------------------------------------------------

    def heads(self, trip: Trip) -> list[int]:
        """One member id per head that shares the costs, in sign-up order, a guest after their host."""
        sharing = {booking.member_id: (booking.order, booking.seats) for booking in trip.going}
        window_opens = trip.starts_at - timedelta(hours=self.settings.late_window_hours)
        for gone in trip.departures:
            # No time means they left after the trip was cancelled, so they still held a place.
            late = self.settings.late_dropout_pays and gone.dropped_at is not None \
                and gone.dropped_at >= window_opens
            if gone.dropped_at is None or late:
                order, seats = sharing.get(gone.member_id, (gone.order, 1))
                sharing[gone.member_id] = (order, max(seats, gone.seats))
        in_order = sorted(sharing.items(), key=lambda item: (item[1][0], item[0]))
        return [member_id for member_id, (_, seats) in in_order for _ in range(seats)]

    def _went(self, trip: Trip, member_id: int) -> bool:
        if trip.settlement is not None:
            return member_id in trip.settlement["went"]
        return member_id in self.heads(trip)

    def _require_on_trip(self, trip: Trip, viewer: Member) -> None:
        if not viewer.organiser and not self._went(trip, viewer.id):
            raise _not_your_trip()

    # ----- costs ----------------------------------------------------------------------------------

    def list_costs(self, trip: Trip, viewer: Member) -> dict:
        self._require_on_trip(trip, viewer)
        return {"total_pence": sum(cost.amount_pence for cost in trip.costs),
                "costs": [cost.to_dict() for cost in trip.costs]}

    def add_cost(self, trip: Trip, by: Member, body: dict) -> dict:
        self._require_on_trip(trip, by)
        self._require_open_accounts(trip)
        payer = by.id if body.get("paid_by") is None else self._payer(by, body["paid_by"])
        cost = Cost(trip.next_cost_id, self._description(body),
                    read_amount(body.get("amount"), self.settings.currency_symbol), payer)
        trip.next_cost_id += 1
        trip.costs.append(cost)
        self._remember(trip, by, "added", cost.id, None, cost)
        return {"id": cost.id}

    def change_cost(self, trip: Trip, by: Member, cost_id: int, body: dict) -> dict:
        cost = self._own_cost(trip, by, cost_id)
        changed = replace(cost)
        if "description" in body:
            changed.description = self._description(body)
        if "amount" in body:
            changed.amount_pence = read_amount(body["amount"], self.settings.currency_symbol)
        if "paid_by" in body:
            changed.paid_by = self._payer(by, body["paid_by"])
        if changed != cost:
            trip.costs[trip.costs.index(cost)] = changed
            self._remember(trip, by, "changed", cost.id, cost, changed)
        return {}

    def delete_cost(self, trip: Trip, by: Member, cost_id: int) -> dict:
        cost = self._own_cost(trip, by, cost_id)
        trip.costs.remove(cost)
        self._remember(trip, by, "deleted", cost.id, cost, None)
        return {}

    def _own_cost(self, trip: Trip, by: Member, cost_id: int) -> Cost:
        self._require_on_trip(trip, by)
        self._require_open_accounts(trip)
        cost = next((cost for cost in trip.costs if cost.id == cost_id), None)
        if cost is None:
            raise not_found("cost")
        if not by.organiser and cost.paid_by != by.id:
            raise Refusal(403, "You can only change or delete costs that you paid.", "not_your_cost")
        return cost

    def _require_open_accounts(self, trip: Trip) -> None:
        if trip.settlement is not None:
            raise Refusal(409, "The accounts for this trip have been settled, so its costs cannot be "
                          "changed. An organiser can reopen them.", "accounts_settled")

    def _description(self, body: dict) -> str:
        description = checks.text(body, "description", "description")
        if not description:
            raise bad_request("Please say what the money was spent on.", "description_required")
        if len(description) > LONGEST_DESCRIPTION:
            raise bad_request(f"Please keep the description to {LONGEST_DESCRIPTION} characters.",
                              "description_too_long")
        return description

    def _payer(self, by: Member, member_id: object) -> int:
        if isinstance(member_id, bool) or not isinstance(member_id, int):
            raise bad_request("Who paid must be given by their member number.", "paid_by_bad")
        if member_id != by.id and not by.organiser:
            raise Refusal(403, "You can only record money that you paid yourself.", "not_your_money")
        if member_id not in self.members:
            raise not_found("member")
        return member_id

    def _remember(self, trip: Trip, by: Member, action: str, cost_id: int,
                  before: Cost | None, after: Cost | None) -> None:
        trip.cost_history.append({
            "at": write_time(self.now), "by": by.id, "by_name": by.name, "action": action,
            "cost_id": cost_id,
            "before": before.to_dict() if before else None,
            "after": after.to_dict() if after else None,
        })

    # ----- settling up ----------------------------------------------------------------------------

    def show_settlement(self, trip: Trip, viewer: Member) -> dict:
        """Organisers see everything; anyone else only their own share and payments."""
        figures = trip.settlement or self._work_out(trip)
        shares, payments = figures["shares"], figures["payments"]
        if not viewer.organiser:
            shares = [share for share in shares if share["member_id"] == viewer.id]
            # Someone who paid for something but did not go may still see what they are owed.
            if not shares and not self._went(trip, viewer.id):
                raise _not_your_trip()
            payments = [p for p in payments if viewer.id in (p["from"], p["to"])]
        return {"settled": trip.settlement is not None, "total_pence": figures["total_pence"],
                "shares": shares, "payments": payments}

    def settle(self, trip: Trip) -> bool:
        """Fix the figures and tell those who owe. False if they were settled already."""
        if trip.settlement is not None:
            return False
        if not trip.has_started(self.now):
            raise Refusal(409, "The accounts can only be settled once the trip has started.",
                          "trip_not_started")
        figures = self._work_out(trip)
        if figures["total_pence"] and not figures["went"]:
            raise Refusal(409, "Nobody is down as having gone on this trip, so there is nobody to "
                          "share its costs.", "nobody_to_share")
        trip.settlement = figures
        self._tell_of_payments(trip)
        return True

    def reopen(self, trip: Trip) -> bool:
        if trip.settlement is None:
            return False
        trip.settlement = None
        return True

    def _work_out(self, trip: Trip) -> dict:
        heads = self.heads(trip)
        owes = dict.fromkeys(heads, 0)
        paid: dict[int, int] = {}
        for cost in trip.costs:
            paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
            if heads:
                for member_id, pence in zip(heads, self._divide(cost.amount_pence, heads)):
                    owes[member_id] += pence
        shares = []
        for member_id in dict.fromkeys(heads + sorted(paid)):
            owed, spent = owes.get(member_id, 0), paid.get(member_id, 0)
            if owed or spent:
                shares.append({"member_id": member_id, "owes_pence": owed, "paid_pence": spent,
                               "balance_pence": spent - owed})
        return {"total_pence": sum(cost.amount_pence for cost in trip.costs), "shares": shares,
                "payments": self._payments(shares) if heads else [], "went": list(dict.fromkeys(heads))}

    def _divide(self, amount_pence: int, heads: list[int]) -> list[int]:
        parts = list(self.split(amount_pence, list(heads)))
        if len(parts) != len(heads) or any(type(p) is not int or p < 0 for p in parts) \
                or sum(parts) != amount_pence:
            raise RuntimeError("The cost splitter's shares do not add up to the cost.")
        return parts

    def _payments(self, shares: list[dict]) -> list[dict]:
        balances = [{"member_id": s["member_id"], "balance_pence": s["balance_pence"]} for s in shares]
        left = {b["member_id"]: b["balance_pence"] for b in balances}
        payments = [{"from": p["from"], "to": p["to"], "amount_pence": p["amount_pence"]}
                    for p in self.plan(balances)]
        for payment in payments:
            amount = payment["amount_pence"]
            if type(amount) is not int or amount <= 0 or not {payment["from"], payment["to"]} <= left.keys():
                raise RuntimeError("The settlement planner returned a payment that makes no sense.")
            left[payment["from"]] += amount
            left[payment["to"]] -= amount
        if any(left.values()):
            raise RuntimeError("The settlement planner's payments do not square everyone.")
        return payments

    def _tell_of_payments(self, trip: Trip) -> None:
        """One mail to each person whose payments differ from what they were last told."""
        due: dict[str, list[list[int]]] = {}
        for payment in trip.settlement["payments"]:
            due.setdefault(str(payment["from"]), []).append([payment["to"], payment["amount_pence"]])
        for mine in due.values():
            mine.sort()
        for key in dict.fromkeys([*due, *trip.told]):
            mine, before = due.get(key, []), trip.told.get(key, [])
            if mine == before:
                continue
            if mine:
                self.notices.append(Notice(tell.OWES, int(key), trip.id, self._owing_words(mine, bool(before))))
            else:
                self.notices.append(Notice(tell.OWES_NOTHING, int(key), trip.id))
        trip.told = due

    def _owing_words(self, mine: list[list[int]], told_before: bool) -> dict:
        symbol = self.settings.currency_symbol
        lines = [f"Pay {money_text(pence, symbol)} to {self._name(member_id)}." for member_id, pence in mine]
        replaces = ("This replaces what we told you before. If you have already paid something, "
                    "please sort out the difference.\n\n") if told_before else ""
        return {"amount": money_text(sum(pence for _, pence in mine), symbol),
                "payments": "\n".join(lines), "replaces": replaces}

    def _name(self, member_id: int) -> str:
        member = self.members.get(member_id)
        return member.name if member else "a former member"


def _not_your_trip() -> Refusal:
    return Refusal(403, "Only those who went on this trip can see or record its costs.", "not_on_trip")
