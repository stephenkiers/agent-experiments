"""A trip's shared costs: who may record them, who shares them, who owes whom, and when they are closed.

- Money is whole pence. A cost is divided among the people who went: every booking going counts one
  person for the member and one for their guest, and the member pays the guest's share. Someone
  who dropped out in the late window still shares costs, unless the club's settings say otherwise.
- Organisers record costs for anyone; a member who is going records their own. A member sees the
  costs and their own balance, nobody else's. Every change is kept in a record.
- Settling needs the trip to have started, freezes the figures, and mails each person who owes.

"""

from __future__ import annotations

from . import notices as tell
from datetime import date

from .clock import day_text, write_time
from .ledger import CATEGORIES, Cost, Ledger
from .money import (BadAmount, convert, percent_of, parse_amount, parse_currency, parse_rate, show_amount,
                    show_foreign)
from .notices import Notice
from .places import TripPlaces
from .records import ClubRecord, Member, Trip
from .refusals import Refusal, bad_request, not_found
from .settling import Rules
from .zones import end_of_day, zone_of

CLUB = "club"
SHOPPING = "shopping"
BEDS = "beds"
FOREIGN_KEYS = ("foreign_amount", "currency", "rate")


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
        money = self._money(body)
        category = self._category(body.get("category"))
        split = self._split(trip, body.get("split"))
        paid_by = self._who_paid(by, body.get("paid_by"))
        cost = Cost(ledger.next_cost_id, description, *money[:1], paid_by.id, by.id, write_time(self.places.now),
                    *money[1:], category=category, split=split)
        ledger.next_cost_id += 1
        ledger.costs.append(cost)
        self._note(ledger, by, "added", cost.id, None, cost)
        return {"id": cost.id}

    def change_cost(self, trip: Trip, by: Member, cost_id: int, body: dict) -> dict:
        ledger, cost = self._cost_to_change(trip, by, cost_id)
        before = Cost.from_dict(cost.to_dict())
        touches_money = "amount" in body or any(key in body for key in FOREIGN_KEYS)
        description = self._description(body.get("description", cost.description))
        money = self._money(body) if touches_money else None
        paid_by = self._who_paid(by, body["paid_by"]) if "paid_by" in body else None
        category = self._category(body["category"]) if "category" in body else cost.category
        split = self._split(trip, body["split"]) if "split" in body else cost.split
        cost.category = category
        cost.split = split
        cost.description = description
        if money is not None:
            cost.amount_pence, cost.foreign_amount_pence, cost.currency, cost.rate = money
        if paid_by is not None:
            cost.paid_by = paid_by.id
        self._note(ledger, by, "changed", cost.id, before, cost)
        return {}

    def check_shopping_amount(self, trip: Trip, body: dict) -> int:
        """The receipt total for the shopping, refused (before anything changes) when it cannot be recorded."""
        amount = self._plain_amount(body)
        self._refuse_if_settled(self._ledger(trip))
        return amount

    def record_shopping(self, trip: Trip, by: Member, amount: int) -> int:
        """The shopping's one cost: made the first time, and its amount changed afterwards."""
        ledger = self._ledger(trip, create=True)
        cost = next((c for c in ledger.costs if c.source == SHOPPING), None)
        if cost is None:
            cost = Cost(ledger.next_cost_id, "Shopping", amount, by.id, by.id, write_time(self.places.now),
                        source=SHOPPING)
            ledger.next_cost_id += 1
            ledger.costs.append(cost)
            self._note(ledger, by, "added", cost.id, None, cost)
        else:
            before = Cost.from_dict(cost.to_dict())
            cost.amount_pence = amount
            cost.foreign_amount_pence = cost.currency = cost.rate = None
            self._note(ledger, by, "changed", cost.id, before, cost)
        return cost.id

    def charge_beds(self, trip: Trip, by: Member, paid_by: Member, beds: list[tuple[int, str, int]]) -> list[int]:
        """One cost per person for their beds, each owed wholly by that person; the last charge's costs go."""
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        for old in [cost for cost in ledger.costs if cost.source == BEDS]:
            ledger.costs.remove(old)
            self._note(ledger, by, "deleted", old.id, old, None)
        ids = []
        for member_id, room_name, pence in beds:
            cost = Cost(ledger.next_cost_id, f"Bed in {room_name}", pence, paid_by.id, by.id,
                        write_time(self.places.now), source=BEDS,
                        split=[{"member_id": member_id, "percent": 100}])
            ledger.next_cost_id += 1
            ledger.costs.append(cost)
            self._note(ledger, by, "added", cost.id, None, cost)
            ids.append(cost.id)
        return ids

    def delete_cost(self, trip: Trip, by: Member, cost_id: int) -> dict:
        ledger, cost = self._cost_to_change(trip, by, cost_id)
        ledger.costs.remove(cost)
        self._note(ledger, by, "deleted", cost.id, cost, None)
        return {}

    def list_costs(self, trip: Trip, viewer: Member, query: dict | None = None) -> dict:
        self._may_see(trip, viewer)
        ledger = self._ledger(trip)
        symbol = self._symbol()
        shown = ledger.costs
        if query and "category" in query:
            wanted = query["category"][0]
            if wanted not in CATEGORIES:
                raise bad_request("The category must be one of: " + ", ".join(CATEGORIES) + ".", "category_bad")
            shown = [cost for cost in shown if cost.category == wanted]
        totals: dict[str, int] = {}
        for cost in ledger.costs:
            key = cost.category or "uncategorised"
            totals[key] = totals.get(key, 0) + cost.amount_pence
        return {"trip_id": trip.id, "settled": ledger.settled is not None,
                "total_pence": sum(cost.amount_pence for cost in shown),
                "category_totals_pence": totals,
                "costs": [self._cost_view(cost, symbol, viewer) for cost in shown]}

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
        if not viewer.organiser:
            payments = [{**p, "from_name": self._seen_name(p["from"]), "to_name": self._seen_name(p["to"])}
                        for p in payments]
        return {"trip_id": trip.id, "settled": ledger.settled is not None,
                "total_pence": figures["total_pence"], "pay_by": figures.get("pay_by"),
                "shares": shares, "payments": [{**p, "paid": bool(p.get("paid", False))} for p in payments]}

    def settle(self, trip: Trip, pay_by: str | None = None) -> bool:
        """Freeze the figures and tell each person who owes. False when it was already settled."""
        ledger = self._ledger(trip, create=True)
        if ledger.settled is not None:
            return False
        if not trip.has_started(self.places.now):
            raise Refusal(409, "This trip has not started yet, so its accounts cannot be settled.",
                          "trip_not_started")
        figures = self._work_out(trip, ledger)
        figures["pay_by"] = pay_by
        ledger.settled = figures
        symbol = self._symbol()
        for payment in figures["payments"]:
            self.places.notices.append(Notice(tell.OWE, payment["from"], trip.id, {
                "amount": show_amount(payment["amount_pence"], symbol), "payee": payment["to_name"]}))
        return True

    def mark_paid(self, trip: Trip, by: Member, body: dict) -> None:
        """Mark a payment as made: the caller's to `to`; an organiser may name whose with `from`."""
        ledger = self._ledger(trip)
        if ledger.settled is None:
            raise Refusal(409, "The costs of this trip are not settled yet, so nothing can be marked as paid.",
                          "not_settled")
        to = body.get("to")
        if isinstance(to, bool) or not isinstance(to, int):
            raise bad_request("Please say who was paid, by member number.", "to_bad")
        payer = by.id
        if "from" in body and body["from"] != by.id:
            if not by.organiser:
                raise Refusal(403, "You can only mark your own payments as made.", "not_your_payment")
            payer = body["from"]
            if isinstance(payer, bool) or not isinstance(payer, int):
                raise bad_request("Please say who paid, by member number.", "from_bad")
        found = [p for p in ledger.settled["payments"] if p["from"] == payer and p["to"] == to]
        if not found:
            raise not_found("payment")
        for payment in found:
            payment["paid"] = True

    def chase_late_payments(self, trip: Trip) -> None:
        """Once the pay-by date is over where a member is, they and the trip's contacts hear of what is unpaid."""
        ledger = self._ledger(trip)
        settled = ledger.settled
        if settled is None or not settled.get("pay_by"):
            return
        day = date.fromisoformat(settled["pay_by"])
        told = settled.setdefault("late_told", [])
        symbol = self._symbol()
        for member_id in dict.fromkeys(p["from"] for p in settled["payments"]):
            unpaid = [p for p in settled["payments"] if p["from"] == member_id and not p.get("paid")]
            member = self.record.member(member_id)
            if not unpaid or member_id in told or member is None:
                continue
            if self.places.now < end_of_day(day, zone_of(member, self.settings)):
                continue
            told.append(member_id)
            what = " and ".join(f"{show_amount(p['amount_pence'], symbol)} to {p['to_name']}" for p in unpaid)
            details = {"what": what, "pay_by": day_text(day)}
            self.places.notices.append(Notice(tell.PAY_LATE, member_id, trip.id, dict(details)))
            self.places.notices.append(Notice(tell.PAY_LATE_CONTACTS, None, trip.id,
                                              {**details, "person": member.name}))

    def reopen(self, trip: Trip) -> bool:
        ledger = self._ledger(trip)
        if ledger.settled is None:
            return False
        ledger.settled = None
        return True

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
            if cost.split:
                for member_id, part in zip([p["member_id"] for p in cost.split], self._split_shares(cost)):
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
                "payments": self._payments(shares), "pay_by": None}

    def _split_shares(self, cost: Cost) -> list[int]:
        """Each member's percent of the cost in whole pence; the penny left over goes to the first."""
        shares = [percent_of(cost.amount_pence, part["percent"]) for part in cost.split]
        left_over = cost.amount_pence - sum(shares)
        if left_over >= 0:
            shares[0] += left_over
        while left_over < 0:  # rounding up gave out too much: take the pennies back, last member first
            for turn in reversed(range(len(shares))):
                if left_over < 0 and shares[turn] > 0:
                    shares[turn] -= 1
                    left_over += 1
        return shares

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
        symbol = self._symbol()
        return [{"from": p["from"], "from_name": self._name(p["from"]), "to": p["to"],
                 "to_name": self._name(p["to"]), "amount_pence": p["amount_pence"],
                 "amount": show_amount(p["amount_pence"], symbol), "paid": False} for p in planned]

    # ----- who may do what ---------------------------------------------------------------------------

    def _may_see(self, trip: Trip, viewer: Member) -> None:
        """Organisers, people going, and a late drop-out the club still charges (they share the costs)."""
        if viewer.organiser or trip.is_going(viewer.id):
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

    def _split(self, trip: Trip, given: object) -> list[dict] | None:
        """[{"member_id", "percent"}]: whole percents from 1 to 100 adding up to 100, each member once,
        each going on the trip. None shares the cost the usual way."""
        if given is None:
            return None
        message = ("The split must list each member sharing the cost with a whole percent from 1 to 100, "
                   "adding up to 100, and each member going on the trip.")
        if not isinstance(given, list) or not given:
            raise bad_request(message, "split_bad")
        parts = []
        for item in given:
            if not isinstance(item, dict):
                raise bad_request(message, "split_bad")
            member_id, percent = item.get("member_id"), item.get("percent")
            if (isinstance(member_id, bool) or not isinstance(member_id, int)
                    or isinstance(percent, bool) or not isinstance(percent, int) or not 1 <= percent <= 100):
                raise bad_request(message, "split_bad")
            parts.append({"member_id": member_id, "percent": percent})
        if len({p["member_id"] for p in parts}) != len(parts) or sum(p["percent"] for p in parts) != 100:
            raise bad_request(message, "split_bad")
        if any(not trip.is_going(p["member_id"]) for p in parts):
            raise bad_request(message, "split_bad")
        return parts

    def _category(self, given: object) -> str | None:
        if given is None:
            return None
        if given not in CATEGORIES:
            raise bad_request("The category must be one of: " + ", ".join(CATEGORIES) + ", or null.",
                              "category_bad")
        return given

    def _description(self, description: object) -> str:
        if not isinstance(description, str) or not description.strip():
            raise bad_request("Please say what the cost was for.", "description_required")
        return description.strip()

    def _money(self, body: dict) -> tuple[int, int | None, str | None, str | None]:
        """(pence, foreign hundredths, currency, rate) from what was typed: an amount, or a foreign
        amount with its currency and rate."""
        given = [key for key in FOREIGN_KEYS if body.get(key) is not None]
        if not given:
            return self._plain_amount(body), None, None, None
        if "amount" in body and body["amount"] is not None:
            raise bad_request("Give either an amount, or a foreign amount with its currency and rate, "
                              "not both.", "amount_and_foreign")
        if "rate" not in given and len(given) == len(FOREIGN_KEYS) - 1:
            return self._at_the_clubs_rate(body)
        if len(given) < len(FOREIGN_KEYS):
            raise bad_request("A cost in another currency needs its foreign amount, currency and rate "
                              "together.", "foreign_incomplete")
        try:
            foreign = parse_amount(body["foreign_amount"])
            currency = parse_currency(body["currency"])
            rate, rate_text = parse_rate(body["rate"])
        except BadAmount as problem:
            raise bad_request(str(problem), "foreign_bad")
        amount = convert(foreign, rate)
        if foreign < 1 or amount < 1:
            raise bad_request("The amount must be more than nothing.", "amount_bad")
        return amount, foreign, currency, rate_text

    def _at_the_clubs_rate(self, body: dict) -> tuple[int, int | None, str | None, str | None]:
        """A foreign amount and currency with no rate: the club's own rate for that currency."""
        try:
            foreign = parse_amount(body["foreign_amount"])
            currency = parse_currency(body["currency"])
        except BadAmount as problem:
            raise bad_request(str(problem), "foreign_bad")
        rate_text = self.settings.exchange_rates.get(currency)
        if rate_text is None:
            raise bad_request(f"The club has no rate for {currency}, so please give the rate.", "rate_unknown")
        amount = convert(foreign, parse_rate(rate_text)[0])
        if foreign < 1 or amount < 1:
            raise bad_request("The amount must be more than nothing.", "amount_bad")
        return amount, foreign, currency, rate_text

    def _plain_amount(self, body: dict) -> int:
        if body.get("amount") is None:
            raise bad_request("Please give the amount of the cost.", "amount_required")
        try:
            amount = parse_amount(body["amount"])
        except BadAmount as problem:
            raise bad_request(str(problem), "amount_bad")
        if amount < 1:
            raise bad_request("The amount must be more than nothing.", "amount_bad")
        return amount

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
        view = {key: value for key, value in cost.to_dict().items()
                if key not in ("foreign_amount_pence", "source")}
        foreign = cost.foreign_amount_pence
        return {**view, "amount": show_amount(cost.amount_pence, symbol), "paid_by_name": name,
                "foreign_amount": show_foreign(foreign) if foreign is not None else None}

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


def _as_seen(cost: Cost | None) -> dict | None:
    if cost is None:
        return None
    return {"description": cost.description, "amount_pence": cost.amount_pence, "paid_by": cost.paid_by}
