"""A trip's shared costs: who may record them, who shares them, who owes whom, and when they are closed.

- Money is whole pence. A cost is divided among the people who went: every booking going counts one
  person for the member and one for their guest, and the member pays the guest's share. Someone
  who dropped out in the late window still shares costs, unless the club's settings say otherwise.
- A cost with a `split` is instead shared only by the members listed, by percent; guests take no
  part. They must be going when the split is given, and go on owing it if they leave afterwards.
- Organisers record costs for anyone; a member who is going records their own. A member sees the
  costs and their own balance, nobody else's. Every change is kept in a record.
- Settling needs the trip to have started, freezes the figures, and mails each person who owes.

"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from . import notices as tell
from .clock import write_time
from .ledger import CATEGORIES, Cost, Ledger
from .money import (BadAmount, convert, format_foreign, parse_amount, parse_currency, parse_rate,
                    show_amount)
from .notices import Notice
from .places import TripPlaces
from .records import ClubRecord, Member, Trip
from .refusals import Refusal, bad_request, not_found
from .settling import Rules, split_by_percent

CLUB = "club"
_FOREIGN_KEYS = ("foreign_amount", "currency", "rate")
_MONEY_KEYS = ("amount",) + _FOREIGN_KEYS
MOST_PENCE = 10 ** 12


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
        description = self._what(body.get("description"))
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

    def record_shopping(self, trip: Trip, by: Member, amount: object, cost_id: int | None) -> int:
        """The shopping receipt as a cost paid by `by`: the cost `cost_id` if it still exists, else a new one.
        The caller's right to do shopping is checked by the meal planner."""
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        pence, foreign = self._how_much({"amount": amount})
        cost = ledger.cost(cost_id) if cost_id is not None else None
        if cost is None:
            cost = Cost(ledger.next_cost_id, "Shopping", pence, by.id, by.id, write_time(self.places.now),
                        *foreign)
            ledger.next_cost_id += 1
            ledger.costs.append(cost)
            self._note(ledger, by, "added", cost.id, None, cost)
        else:
            before = Cost.from_dict(cost.to_dict())
            cost.amount_pence = pence
            cost.foreign_amount, cost.currency, cost.rate = foreign
            self._note(ledger, by, "changed", cost.id, before, cost)
        return cost.id

    def charge_beds(self, trip: Trip, by: Member, paid_by: object) -> list[int]:
        """One cost for each person going whose room has a price, owed by them alone, in place of the
        costs of the last charge. The caller checks that `by` is an organiser."""
        self._refuse_if_settled(self._ledger(trip))
        if isinstance(paid_by, bool) or not isinstance(paid_by, int):
            raise bad_request("Please say who paid for the beds, by their member number.", "paid_by_bad")
        payer = self.record.member(paid_by)
        if payer is None or not payer.active:
            raise bad_request("We could not find the member who paid for the beds.", "paid_by_bad")
        ledger = self._ledger(trip, create=True)
        for cost in [cost for cost in ledger.costs if cost.id in ledger.bed_cost_ids]:
            ledger.costs.remove(cost)
            self._note(ledger, by, "deleted", cost.id, cost, None)
        ledger.bed_cost_ids = []
        for booking in trip.going:
            room = trip.hut.room(trip.hut.assigned.get(booking.member_id)) if trip.hut else None
            if room is None or room.price_pence is None:
                continue
            cost = Cost(ledger.next_cost_id, f"Bed in {room.name}", room.price_pence * booking.seats,
                        payer.id, by.id, write_time(self.places.now), category="beds",
                        split=[{"member_id": booking.member_id, "percent": 100}])
            ledger.next_cost_id += 1
            ledger.costs.append(cost)
            ledger.bed_cost_ids.append(cost.id)
            self._note(ledger, by, "added", cost.id, None, cost)
        return list(ledger.bed_cost_ids)

    def change_cost(self, trip: Trip, by: Member, cost_id: int, body: dict) -> dict:
        ledger, cost = self._cost_to_change(trip, by, cost_id)
        before = Cost.from_dict(cost.to_dict())
        description = self._what(body["description"]) if "description" in body else None
        money = None
        if any(key in body for key in _MONEY_KEYS):
            money = self._how_much(body, recorded=cost)
        category = self._category(body["category"]) if "category" in body else cost.category
        split = self._split(trip, body["split"]) if "split" in body else cost.split
        if description is not None:
            cost.description = description
        if money is not None:
            cost.amount_pence = money[0]
            cost.foreign_amount, cost.currency, cost.rate = money[1]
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

    def list_costs(self, trip: Trip, viewer: Member, category: str | None = None) -> dict:
        """With `category`, only those costs and their total; the totals by category cover them all."""
        self._may_see(trip, viewer)
        if category is not None:
            category = self._category(category)
        ledger = self._ledger(trip)
        symbol = self._symbol()
        listed = [cost for cost in ledger.costs if category is None or cost.category == category]
        totals: dict[str, int] = {}
        for cost in ledger.costs:
            key = cost.category or "uncategorised"
            totals[key] = totals.get(key, 0) + cost.amount_pence
        return {"trip_id": trip.id, "settled": ledger.settled is not None,
                "total_pence": sum(cost.amount_pence for cost in listed),
                "category_totals_pence": totals,
                "costs": [self._cost_view(cost, symbol, viewer) for cost in listed]}

    def change_record(self, trip: Trip) -> dict:
        return {"log": list(self._ledger(trip).log)}

    # ----- who owes whom -----------------------------------------------------------------------------

    def settlement(self, trip: Trip, viewer: Member) -> dict:
        self._may_see(trip, viewer)
        ledger = self._ledger(trip)
        figures = ledger.settled if ledger.settled is not None else self._work_out(trip, ledger)
        shares = figures["shares"]
        payments = [{**p, "amount": show_amount(p["amount_pence"], self._symbol()), "paid": p.get("paid", False)}
                    for p in figures["payments"]]
        if not viewer.organiser:
            shares = [share for share in shares if share["member_id"] == viewer.id]
            payments = [p for p in payments if viewer.id in (p["from"], p["to"])]
        if not viewer.organiser:
            payments = [{**p, "from_name": self._seen_name(p["from"]), "to_name": self._seen_name(p["to"])}
                        for p in payments]
        return {"trip_id": trip.id, "settled": ledger.settled is not None, "pay_by": figures.get("pay_by"),
                "total_pence": figures["total_pence"], "shares": shares, "payments": payments}

    def settle(self, trip: Trip, pay_by: str | None = None) -> bool:
        """Freeze the figures and tell each person who owes. False when it was already settled."""
        ledger = self._ledger(trip, create=True)
        if ledger.settled is not None:
            return False
        if not trip.has_started(self.places.now):
            raise Refusal(409, "This trip has not started yet, so its accounts cannot be settled.",
                          "trip_not_started")
        figures = self._work_out(trip, ledger)
        ledger.settled = {**figures, "pay_by": pay_by}
        symbol = self._symbol()
        for payment in figures["payments"]:
            self.places.notices.append(Notice(tell.OWE, payment["from"], trip.id, {
                "amount": show_amount(payment["amount_pence"], symbol), "payee": payment["to_name"]}))
        return True

    def mark_paid(self, trip: Trip, payer: int, payee: int) -> bool:
        """Mark what `payer` owes `payee` as paid. False when it already was."""
        ledger = self._ledger(trip)
        if ledger.settled is None:
            raise Refusal(409, "The accounts for this trip are not settled yet.", "accounts_not_settled")
        found = [p for p in ledger.settled["payments"] if p["from"] == payer and p["to"] == payee]
        if not found:
            raise not_found("payment")
        unpaid = [p for p in found if not p.get("paid")]
        for payment in unpaid:
            payment["paid"] = True
        return bool(unpaid)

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
            for person, part in self._parts(cost, people):
                owes[person] = owes.get(person, 0) + part
        shares = [{"member_id": member_id, "name": self._name(member_id),
                   "owes_pence": owes.get(member_id, 0), "paid_pence": paid.get(member_id, 0),
                   "balance_pence": paid.get(member_id, 0) - owes.get(member_id, 0)}
                  for member_id in sorted(set(owes) | set(paid))]
        return {"total_pence": sum(cost.amount_pence for cost in ledger.costs), "shares": shares,
                "payments": self._payments(shares)}

    def _parts(self, cost: Cost, people: list[int]) -> list[tuple[int, int]]:
        """(member who owes, pence) for one cost; `people` are those who share it the usual way."""
        if cost.split is not None:
            parts = split_by_percent(cost.amount_pence, [part["percent"] for part in cost.split])
            return [(part["member_id"], pence) for part, pence in zip(cost.split, parts)]
        if not people:
            return []
        parts = self.rules.split(cost.amount_pence, list(people))
        if (not isinstance(parts, list) or len(parts) != len(people) or sum(parts) != cost.amount_pence
                or any(isinstance(part, bool) or not isinstance(part, int) for part in parts)):
            raise RuntimeError("the cost splitter did not divide the cost exactly")
        return list(zip(people, parts))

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
                 "amount": show_amount(p["amount_pence"], symbol)} for p in planned]

    # ----- who may do what ---------------------------------------------------------------------------

    def _may_see(self, trip: Trip, viewer: Member) -> None:
        """Organisers, people going, and anyone else the club still charges: a late drop-out, or a
        member named in a cost's split."""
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

    def _what(self, description: object) -> str:
        if not isinstance(description, str) or not description.strip():
            raise bad_request("Please say what the cost was for.", "description_required")
        return description.strip()

    def _category(self, category: object) -> str | None:
        if category is not None and category not in CATEGORIES:
            raise bad_request(f"The category must be one of {', '.join(CATEGORIES)}.", "category_bad")
        return category

    def _split(self, trip: Trip, given: object) -> list[dict] | None:
        if given is None:
            return None

        def whole(value: object) -> bool:
            return isinstance(value, int) and not isinstance(value, bool)

        def refuse(message: str) -> Refusal:
            return bad_request(message, "split_bad")

        if not isinstance(given, list) or not all(
                isinstance(part, dict) and whole(part.get("member_id")) and whole(part.get("percent"))
                for part in given):
            raise refuse("The split must be a list of members, each with a member_id and a percent "
                         "that is a whole number.")
        if not all(1 <= part["percent"] <= 100 for part in given):
            raise refuse("Each percent in the split must be from 1 to 100.")
        if sum(part["percent"] for part in given) != 100:
            raise refuse("The percents in the split must add up to 100.")
        members = [part["member_id"] for part in given]
        if len(set(members)) != len(members):
            raise refuse("Each member can be listed only once in the split.")
        if not all(trip.is_going(member_id) for member_id in members):
            raise refuse("Everyone in the split must be going on the trip.")
        return [{"member_id": part["member_id"], "percent": part["percent"]} for part in given]

    def _how_much(self, body: dict, recorded: Cost | None = None) -> tuple[int, tuple[str | None, str | None, str | None]]:
        """Pence, and the (foreign amount, currency, rate) it came from, all None for an ordinary cost.
        With no rate given, a cost already `recorded` in that currency keeps its own; any other takes
        the club's."""
        abroad = [key for key in _FOREIGN_KEYS if key in body]
        if "amount" in body and abroad:
            raise bad_request("Give either an amount or a foreign amount with its currency and rate, "
                              "not both.", "amount_bad")
        if abroad:
            if "foreign_amount" not in body or "currency" not in body:
                raise bad_request("A cost in another currency needs foreign_amount and currency together.",
                                  "foreign_incomplete")
            try:
                hundredths = parse_amount(body["foreign_amount"])
                currency = parse_currency(body["currency"])
                given = body.get("rate")
                if given is None:
                    given = self._known_rate(currency, recorded)
                    # not parse_rate: the settings put no upper limit on a club rate
                    text, rate = given, Decimal(given)
                else:
                    text, rate = parse_rate(given)
                if hundredths < 1:
                    raise BadAmount("The foreign amount must be more than nothing.")
                pence = convert(hundredths, rate)
            except BadAmount as problem:
                raise bad_request(str(problem), "amount_bad")
            except InvalidOperation:  # too large even to round
                pence = MOST_PENCE + 1
            if pence < 1 or pence > MOST_PENCE:
                raise bad_request("That comes to no pence, or too many; please check the amount and "
                                  "rate.", "amount_bad")
            return pence, (format_foreign(hundredths), currency, text)
        if body.get("amount") is None:
            raise bad_request("Please give the amount of the cost.", "amount_required")
        try:
            amount = parse_amount(body["amount"])
        except BadAmount as problem:
            raise bad_request(str(problem), "amount_bad")
        if amount < 1:
            raise bad_request("The amount must be more than nothing.", "amount_bad")
        return amount, (None, None, None)

    def _known_rate(self, currency: str, recorded: Cost | None) -> str:
        if recorded is not None and recorded.currency == currency:
            return recorded.rate
        rate = self.settings.exchange_rates.get(currency)
        if rate is None:
            raise bad_request(f"The club has no exchange rate for {currency}, so please give the rate "
                              "with the cost.", "rate_missing")
        return rate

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


def _as_seen(cost: Cost | None) -> dict | None:
    if cost is None:
        return None
    return {"description": cost.description, "amount_pence": cost.amount_pence, "paid_by": cost.paid_by,
            "foreign_amount": cost.foreign_amount, "currency": cost.currency, "rate": cost.rate,
            "category": cost.category, "split": cost.split}
