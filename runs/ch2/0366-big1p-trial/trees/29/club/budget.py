"""A trip's shared costs: who may record them, who shares them, who owes whom, and when they are closed.

- Money is whole pence. A cost paid in another currency is turned into pence at the rate given,
  and keeps what was paid and the rate. A cost is divided among the people who went: every booking going counts one
  person for the member and one for their guest, and the member pays the guest's share. Someone
  who dropped out in the late window still shares costs, unless the club's settings say otherwise.
- Organisers record costs for anyone; a member who is going records their own. A member sees the
  costs and their own balance, nobody else's. Every change is kept in a record.
- A cost may be put in a category, to show what the money went on. It plays no part in the sharing.
- A cost may instead be split by percent between named members who are going. Only they share it,
  guests take no part, and the odd pennies go to the first named.
- Settling needs the trip to have started, freezes the figures, and mails each person who owes.
  It may give a date to pay by. Payments are marked as made by whoever owes them, or an organiser.
  Chasing what is late is in pay_watch.py.
"""

from __future__ import annotations

import re
from datetime import date
from fractions import Fraction

from . import notices as tell
from .clock import write_time
from .ledger import Cost, Ledger
from .money import BadAmount, parse_amount, parse_rate, show_amount, whole_pence
from .notices import Notice
from .places import TripPlaces
from .records import ClubRecord, Member, Trip
from .refusals import Refusal, bad_request, not_found
from .settling import Rules

CLUB = "club"
FOREIGN = ("foreign_amount", "currency", "rate")
CATEGORIES = ("travel", "food", "beds", "other")
UNCATEGORISED = "uncategorised"   # the name in the totals for costs with no category
_CURRENCY = re.compile(r"[A-Za-z]{3}")
_LONGEST_FOREIGN_AMOUNT = 30
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}", re.ASCII)


class TripBudget:
    """The rules for money on trips, for one moment (`places` carries the time and the mail to send)."""

    def __init__(self, record: ClubRecord, rules: Rules, places: TripPlaces):
        self.record = record
        self.rules = rules
        self.places = places
        self.settings = places.settings

    # ----- who dropped out late ---------------------------------------------------------------

    def note_late_drop(self, trip: Trip, member_id: int, heads: int, ahead: list[int]) -> None:
        """`ahead` is who was going before them in sign-up order, so they keep their place."""
        drops = self._ledger(trip, create=True).late_drops
        drops[:] = [drop for drop in drops if drop["member_id"] != member_id]
        drops.append({"member_id": member_id, "heads": heads, "ahead": list(ahead)})

    # ----- the costs ---------------------------------------------------------------------------------

    def add_cost(self, trip: Trip, by: Member, body: dict) -> dict:
        self._may_record(trip, by)
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        description = self._description(body.get("description"))
        amount, foreign = self._how_much(body)
        paid_by = self._who_paid(by, body.get("paid_by"))
        category = self._category(body.get("category"))
        split = self._split(trip, body.get("split"))
        cost = Cost(ledger.next_cost_id, description, amount, paid_by.id, by.id, write_time(self.places.now),
                    *foreign, category=category, split=split)
        ledger.next_cost_id += 1
        ledger.costs.append(cost)
        self._note(ledger, by, "added", cost.id, None, cost)
        return {"id": cost.id}

    def record_shopping(self, trip: Trip, by: Member, typed: object) -> int:
        """The one cost of the trip's shopping: made and paid by `by`, or, if it is there already,
        given the new amount. The caller has checked that `by` may mark the shopping done, which is
        enough: a shopper need not be going, nor have entered the cost they are correcting."""
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        amount, foreign = self._how_much({"amount": typed})
        cost = ledger.cost(ledger.shopping_cost_id)
        if cost is None:
            cost = Cost(ledger.next_cost_id, "Shopping", amount, by.id, by.id, write_time(self.places.now))
            ledger.next_cost_id += 1
            ledger.costs.append(cost)
            ledger.shopping_cost_id = cost.id
            self._note(ledger, by, "added", cost.id, None, cost)
        else:
            before = Cost.from_dict(cost.to_dict())
            cost.amount_pence = amount
            cost.foreign_amount, cost.currency, cost.rate = foreign
            self._note(ledger, by, "changed", cost.id, before, cost)
        return cost.id

    def charge_beds(self, trip: Trip, by: Member, body: dict) -> dict:
        """One cost for the bed of each person going whose room has a price, all of it theirs.
        The costs of the last charge are taken out first. The caller has checked `by` is an organiser."""
        given = body.get("paid_by")
        payer = self.record.member(given) if type(given) is int else None
        if payer is None or not payer.active:
            raise bad_request("Please say which member paid for the beds, by their member number.",
                              "paid_by_bad")
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        for cost_id in ledger.bed_cost_ids:
            old = ledger.cost(cost_id)
            if old is not None:   # it may have been deleted by hand since
                ledger.costs.remove(old)
                self._note(ledger, by, "deleted", old.id, old, None)
        ledger.bed_cost_ids = []
        for booking in trip.going:
            hut = trip.hut
            room = hut.room(hut.assigned.get(booking.member_id, "")) if hut else None
            if room is None or room.price_pence is None:
                continue
            cost = Cost(ledger.next_cost_id, f"Bed in {room.name}", room.price_pence * booking.seats,
                        payer.id, by.id, write_time(self.places.now), category="beds",
                        split=[{"member_id": booking.member_id, "percent": 100}])
            ledger.next_cost_id += 1
            ledger.costs.append(cost)
            ledger.bed_cost_ids.append(cost.id)
            self._note(ledger, by, "added", cost.id, None, cost)
        return {"cost_ids": list(ledger.bed_cost_ids)}

    def change_cost(self, trip: Trip, by: Member, cost_id: int, body: dict) -> dict:
        ledger, cost = self._cost_to_change(trip, by, cost_id)
        before = Cost.from_dict(cost.to_dict())
        description, amount = cost.description, cost.amount_pence
        foreign = (cost.foreign_amount, cost.currency, cost.rate)
        if "description" in body:
            description = self._description(body["description"])
        if "amount" in body or any(body.get(key) is not None for key in FOREIGN):
            amount, foreign = self._how_much(body)
        category = self._category(body["category"]) if "category" in body else cost.category
        split = self._split(trip, body["split"]) if "split" in body else cost.split
        cost.description, cost.amount_pence = description, amount
        cost.foreign_amount, cost.currency, cost.rate = foreign
        if "paid_by" in body:
            cost.paid_by = self._who_paid(by, body["paid_by"]).id
        cost.category = category
        cost.split = split
        self._note(ledger, by, "changed", cost.id, before, cost)
        return {}

    def delete_cost(self, trip: Trip, by: Member, cost_id: int) -> dict:
        ledger, cost = self._cost_to_change(trip, by, cost_id)
        ledger.costs.remove(cost)
        self._note(ledger, by, "deleted", cost.id, cost, None)
        return {}

    def list_costs(self, trip: Trip, viewer: Member, wanted: list[str] | None = None) -> dict:
        """`wanted` is the category asked for, as given in the address; None lists every cost."""
        self._may_see(trip, viewer)
        ledger = self._ledger(trip)
        costs = ledger.costs
        if wanted is not None:
            if len(wanted) != 1 or wanted[0] not in CATEGORIES:
                raise _bad_category()
            costs = [cost for cost in costs if cost.category == wanted[0]]
        totals: dict[str, int] = {}
        for cost in ledger.costs:
            name = cost.category or UNCATEGORISED
            totals[name] = totals.get(name, 0) + cost.amount_pence
        symbol = self._symbol()
        views = [self._cost_view(cost, symbol, viewer) for cost in costs]
        if not viewer.organiser and trip.hut is not None and trip.hut.held:
            # members are not yet told rooms, so a bed cost must not name one
            for view in views:
                if view["id"] in ledger.bed_cost_ids:
                    view["description"] = "Bed"
        return {"trip_id": trip.id, "settled": ledger.settled is not None,
                "total_pence": sum(cost.amount_pence for cost in costs),
                "category_totals_pence": totals,
                "costs": views}

    def change_record(self, trip: Trip) -> dict:
        return {"log": list(self._ledger(trip).log)}

    # ----- who owes whom -----------------------------------------------------------------------------

    def settlement(self, trip: Trip, viewer: Member) -> dict:
        self._may_see(trip, viewer)
        ledger = self._ledger(trip)
        figures = ledger.settled if ledger.settled is not None else self._work_out(trip, ledger)
        shares, payments = figures["shares"], figures["payments"]
        if not viewer.organiser:
            shares = [share for share in shares if share["member_id"] == viewer.id]
            payments = [p for p in payments if viewer.id in (p["from"], p["to"])]
        symbol = self._symbol()
        payments = [{**p, "paid": p.get("paid", False), "amount": show_amount(p["amount_pence"], symbol)}
                    for p in payments]
        if not viewer.organiser:
            payments = [{**p, "from_name": self._seen_name(p["from"]), "to_name": self._seen_name(p["to"])}
                        for p in payments]
        return {"trip_id": trip.id, "settled": ledger.settled is not None,
                "total_pence": figures["total_pence"], "shares": shares, "payments": payments,
                "pay_by": figures.get("pay_by")}

    def settle(self, trip: Trip, body: dict) -> bool:
        """Freeze the figures and tell each person who owes. False when it was already settled,
        which leaves the date to pay by as it was."""
        pay_by = self._pay_by(body.get("pay_by"))
        ledger = self._ledger(trip, create=True)
        if ledger.settled is not None:
            return False
        if not trip.has_started(self.places.now):
            raise Refusal(409, "This trip has not started yet, so its accounts cannot be settled.",
                          "trip_not_started")
        figures = self._work_out(trip, ledger)
        for payment in figures["payments"]:
            payment["paid"] = False
        ledger.settled = {**figures, "pay_by": pay_by, "late_told": []}
        symbol = self._symbol()
        for payment in figures["payments"]:
            self.places.notices.append(Notice(tell.OWE, payment["from"], trip.id, {
                "amount": show_amount(payment["amount_pence"], symbol), "payee": payment["to_name"]}))
        return True

    def reopen(self, trip: Trip) -> bool:
        ledger = self._ledger(trip)
        if ledger.settled is None:
            return False
        ledger.settled = None   # the date to pay by and the paid marks go with the figures
        return True

    def mark_paid(self, trip: Trip, by: Member, body: dict) -> int | None:
        """Mark the payment from `from` (the caller unless given) to `to` as made. Returns who it
        is from if it was not already marked, else None."""
        to, given = body.get("to"), body.get("from")
        if type(to) is not int:
            raise bad_request("Please say who was paid, by their member number.", "to_bad")
        if given is not None and type(given) is not int:
            raise bad_request("Please say who paid, by their member number.", "from_bad")
        payer = by.id if given is None else given
        if payer != by.id and not by.organiser:
            raise Refusal(403, "You can only mark your own payments as made.", "not_your_payment")
        settled = self._ledger(trip).settled
        if settled is None:
            raise Refusal(409, "The accounts for this trip are not settled yet.", "accounts_not_settled")
        found = [p for p in settled["payments"] if p["from"] == payer and p["to"] == to]
        if not found:
            raise Refusal(404, "There is no such payment for this trip.", "not_found")
        unmarked = [p for p in found if not p["paid"]]
        for payment in unmarked:
            payment["paid"] = True
        return payer if unmarked else None

    # ----- the sums ----------------------------------------------------------------------------------

    def people_sharing(self, trip: Trip, ledger: Ledger) -> list[int]:
        """One entry per person who went, in the order they signed up: a member, then their guest.
        Those who dropped out in the late window, if the club says they still pay, keep their place
        in that order."""
        groups: list[tuple[int, int]] = [(booking.member_id, booking.seats)
                                         for booking in trip.going]
        if self._late_drop_outs_pay():
            for drop in ledger.late_drops:
                if trip.is_going(drop["member_id"]):
                    continue
                before = [at for at, (member_id, _) in enumerate(groups) if member_id in drop.get("ahead", [])]
                groups.insert(max(before) + 1 if before else 0, (drop["member_id"], drop["heads"]))
        return [member_id for member_id, heads in groups for _ in range(heads)]

    def _work_out(self, trip: Trip, ledger: Ledger) -> dict:
        people = self.people_sharing(trip, ledger)
        owes: dict[int, int] = {}
        paid: dict[int, int] = {}
        for cost in ledger.costs:
            paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
            if cost.split is not None:
                for member_id, part in _by_percent(cost.amount_pence, cost.split):
                    owes[member_id] = owes.get(member_id, 0) + part
                continue
            if not people:
                continue
            parts = self.rules.split(cost.amount_pence, list(people))
            if (not isinstance(parts, list) or len(parts) != len(people) or sum(parts) != cost.amount_pence
                    or any(isinstance(part, bool) or not isinstance(part, int) for part in parts)):
                raise RuntimeError("the cost splitter did not divide the cost exactly")
            for person, part in zip(people, parts):
                owes[person] = owes.get(person, 0) + part
        shares = [{"member_id": member_id, "name": self._name(member_id),
                   "owes_pence": owes.get(member_id, 0), "paid_pence": paid.get(member_id, 0),
                   "balance_pence": paid.get(member_id, 0) - owes.get(member_id, 0)}
                  for member_id in sorted(set(owes) | set(paid))]
        return {"total_pence": sum(cost.amount_pence for cost in ledger.costs), "shares": shares,
                "payments": self._payments(shares)}

    def _payments(self, shares: list[dict]) -> list[dict]:
        balances = [{"member_id": s["member_id"], "balance_pence": s["balance_pence"]}
                    for s in shares if s["balance_pence"] != 0]
        if sum(b["balance_pence"] for b in balances) != 0:
            return []  # nobody went, so there is nobody to ask
        planned = self.rules.plan([dict(b) for b in balances])
        net = {b["member_id"]: b["balance_pence"] for b in balances}
        for p in planned:
            net[p["from"]] = net.get(p["from"], 0) + p["amount_pence"]
            net[p["to"]] = net.get(p["to"], 0) - p["amount_pence"]
        if any(p["amount_pence"] <= 0 for p in planned) or any(net.values()):
            raise RuntimeError("the settlement planner's payments do not settle everyone")
        return [{"from": p["from"], "from_name": self._name(p["from"]), "to": p["to"],
                 "to_name": self._name(p["to"]), "amount_pence": p["amount_pence"]} for p in planned]

    # ----- who may do what ---------------------------------------------------------------------------

    def _may_see(self, trip: Trip, viewer: Member) -> None:
        """Organisers, people going, a late drop-out the club still charges, and anyone named in a
        cost's split (they share the costs)."""
        if viewer.organiser or trip.is_going(viewer.id):
            return
        if any(part["member_id"] == viewer.id
               for cost in self._ledger(trip).costs for part in cost.split or []):
            return
        if self._late_drop_outs_pay() and any(
                d["member_id"] == viewer.id for d in self._ledger(trip).late_drops):
            return
        raise Refusal(403, "Only people who went on this trip can see its costs.", "not_on_trip")

    def _may_record(self, trip: Trip, by: Member) -> None:
        if not (by.organiser or trip.is_going(by.id)):
            raise Refusal(403, "Only people going on this trip can record its costs.", "not_on_trip")

    def _cost_to_change(self, trip: Trip, by: Member, cost_id: int) -> tuple[Ledger, Cost]:
        ledger = self._ledger(trip, create=True)
        cost = ledger.cost(cost_id)
        if cost is None:
            raise not_found("cost")
        if not (by.organiser or cost.entered_by == by.id):
            raise Refusal(403, "You can only change a cost that you recorded yourself.", "not_your_cost")
        self._refuse_if_settled(ledger)
        return ledger, cost

    def _refuse_if_settled(self, ledger: Ledger) -> None:
        if ledger.settled is not None:
            raise Refusal(409, "The accounts for this trip are settled, so the costs can no longer be "
                               "changed.", "accounts_settled")

    def _who_paid(self, by: Member, given: object) -> Member:
        if given is None or given == by.id:
            return by
        if isinstance(given, bool) or not isinstance(given, int):
            raise bad_request("The person who paid must be given by their member number.", "paid_by_bad")
        if not by.organiser:
            raise Refusal(403, "You can only record a cost that you paid yourself.", "not_your_cost")
        payer = self.record.member(given)
        if payer is None or not payer.active:
            raise not_found("member")
        return payer

    def _pay_by(self, given: object) -> str | None:
        if given is None:
            return None
        if isinstance(given, str) and _DATE.fullmatch(given):
            try:
                return date.fromisoformat(given).isoformat()
            except ValueError:
                pass
        raise bad_request("The date to pay by must be a real date written as YYYY-MM-DD.", "pay_by_bad")

    def _description(self, given: object) -> str:
        if not isinstance(given, str) or not given.strip():
            raise bad_request("Please say what the cost was for.", "description_required")
        return given.strip()

    def _category(self, given: object) -> str | None:
        if given is not None and given not in CATEGORIES:
            raise _bad_category()
        return given

    def _split(self, trip: Trip, given: object) -> list[dict] | None:
        if given is None:
            return None
        if not isinstance(given, list) or not all(isinstance(part, dict) for part in given):
            raise _bad_split("The split must be a list of member numbers, each with a percent.")
        split: list[dict] = []
        named: set[int] = set()
        for part in given:
            member_id, percent = part.get("member_id"), part.get("percent")
            if type(member_id) is not int:
                raise _bad_split("Each part of the split needs a member number.")
            if type(percent) is not int or not 1 <= percent <= 100:
                raise _bad_split("Each percent must be a whole number from 1 to 100.")
            if member_id in named:
                raise _bad_split("A member can only be listed once in a split.")
            if not trip.is_going(member_id):
                raise _bad_split("Everyone in a split must be going on the trip.")
            named.add(member_id)
            split.append({"member_id": member_id, "percent": percent})
        if sum(part["percent"] for part in split) != 100:
            raise _bad_split("The percents must add up to 100.")
        return split

    def _how_much(self, body: dict) -> tuple[int, tuple[str | None, str | None, str | None]]:
        """The pence of a cost, and its foreign amount, currency and rate (all None if ordinary)."""
        given = [body.get(key) is not None for key in FOREIGN]
        if any(given):
            if body.get("amount") is not None:
                raise bad_request("Please give either the amount or the foreign amount, currency and "
                                  "rate, not both.", "amount_twice")
            if body.get("foreign_amount") is None or body.get("currency") is None:
                raise bad_request("For another currency, please give the foreign amount and the currency "
                                  "together.", "foreign_incomplete")
            return self._converted(body["foreign_amount"], body["currency"], body.get("rate"))
        if body.get("amount") is None:
            raise bad_request("Please give the amount of the cost.", "amount_required")
        try:
            amount = parse_amount(body["amount"])
        except BadAmount as problem:
            raise bad_request(str(problem), "amount_bad")
        if amount < 1:
            raise bad_request("The amount must be more than nothing.", "amount_bad")
        return amount, (None, None, None)

    def _converted(self, foreign_amount: object, currency: object, rate: object) -> tuple[int, tuple[str, str, str]]:
        wanted = "The foreign amount must be a number above 0 such as 1500 or 25.50."
        if len(str(foreign_amount)) > _LONGEST_FOREIGN_AMOUNT:
            raise bad_request(wanted, "foreign_amount_bad")
        try:
            hundredths = parse_amount(foreign_amount)
        except BadAmount:
            raise bad_request(wanted, "foreign_amount_bad")
        if hundredths < 1:
            raise bad_request(wanted, "foreign_amount_bad")
        if not isinstance(currency, str) or not _CURRENCY.fullmatch(currency.strip()):
            raise bad_request("The currency must be three letters, such as KGS.", "currency_bad")
        code = currency.strip().upper()
        if rate is None:
            rate = self.settings.exchange_rates.get(code)
            if rate is None:
                raise bad_request(f"The club has no rate for {code}, so please give the rate too.",
                                  "rate_missing")
        try:
            worth, rate_text = parse_rate(rate)
        except BadAmount as problem:
            raise bad_request(str(problem), "rate_bad")
        # hundredths of a unit times pounds per unit is pence
        amount = whole_pence(Fraction(hundredths) * worth)
        if amount < 1:
            raise bad_request("At that rate the cost comes to nothing.", "amount_bad")
        return amount, (show_amount(hundredths, ""), code, rate_text)

    # ----- small things ------------------------------------------------------------------------------

    def _ledger(self, trip: Trip, create: bool = False) -> Ledger:
        if create:
            return self.record.ledgers.setdefault(trip.id, Ledger())
        return self.record.ledgers.get(trip.id) or Ledger()

    def _note(self, ledger: Ledger, by: Member, action: str, cost_id: int, before: Cost | None,
              after: Cost | None) -> None:
        """nothing is overwritten without a trace; a deleted cost leaves the list but not the record."""
        ledger.log.append({"at": write_time(self.places.now), "by": by.email, "action": action,
                           "cost_id": cost_id, "before": _as_seen(before), "after": _as_seen(after)})

    def _cost_view(self, cost: Cost, symbol: str, viewer: Member) -> dict:
        name = self._name(cost.paid_by) if viewer.organiser else self._seen_name(cost.paid_by)
        return {**cost.to_dict(), "amount": show_amount(cost.amount_pence, symbol), "paid_by_name": name}

    def _seen_name(self, member_id: int) -> str:
        """What a plain member sees of another member: first name and initial, as in a room."""
        member = self.record.member(member_id)
        return member.short_name if member else "Former member"

    def _name(self, member_id: int) -> str:
        member = self.record.member(member_id)
        return member.name if member else "Former member"

    def _symbol(self) -> str:
        return self.settings.currency_symbol

    def _late_drop_outs_pay(self) -> bool:
        return self.settings.late_dropout_pays


def _bad_category() -> Refusal:
    return bad_request("The category must be travel, food, beds or other.", "category_bad")


def _bad_split(message: str) -> Refusal:
    return bad_request(message, "split_bad")


def _by_percent(amount_pence: int, split: list[dict]) -> list[tuple[int, int]]:
    """Each named member's pence: their percent rounded down, the odd pennies to the first."""
    parts = [amount_pence * part["percent"] // 100 for part in split]
    parts[0] += amount_pence - sum(parts)
    return [(part["member_id"], pence) for part, pence in zip(split, parts)]


def _as_seen(cost: Cost | None) -> dict | None:
    if cost is None:
        return None
    seen = {"description": cost.description, "amount_pence": cost.amount_pence, "paid_by": cost.paid_by}
    if cost.currency is not None:
        seen.update(foreign_amount=cost.foreign_amount, currency=cost.currency, rate=cost.rate)
    if cost.category is not None:
        seen["category"] = cost.category
    if cost.split is not None:
        seen["split"] = [dict(part) for part in cost.split]
    return seen
