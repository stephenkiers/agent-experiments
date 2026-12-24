"""A trip's shared costs: who may record them, who shares them, who owes whom, and when they are closed.

- Money is whole pence. A cost is divided among the people who went: every booking going counts one
  person for the member and one for their guest, and the member pays the guest's share. Someone
  who dropped out in the late window still shares costs, unless the club's settings say otherwise.
- Organisers record costs for anyone; a member who is going records their own. A member sees the
  costs and their own balance, nobody else's. Every change is kept in a record.
- Settling needs the trip to have started, freezes the figures, and mails each person who owes.

"""

from __future__ import annotations

from datetime import date

from . import notices as tell
from .clock import write_time
from .dates import end_of_day
from .ledger import Cost, Ledger
from .money import BadAmount, convert, parse_amount, parse_rate, percent_of, show_amount, show_foreign
from .notices import Notice
from .places import TripPlaces
from .records import ClubRecord, Member, Trip
from .refusals import Refusal, bad_request, not_found
from .settling import Rules

CLUB = "club"
FOREIGN_KEYS = ("foreign_amount", "currency", "rate")
CATEGORIES = ("travel", "food", "beds", "other")
PRICE_KEYS = ("amount",) + FOREIGN_KEYS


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
        price = self._how_much(body)
        paid_by = self._who_paid(by, body.get("paid_by"))
        category = self._category(body["category"]) if "category" in body else None
        split = self._split(trip, body["split"]) if "split" in body else None
        cost = Cost(ledger.next_cost_id, description, price["amount_pence"], paid_by.id, by.id,
                    write_time(self.places.now), price["foreign_amount"], price["currency"], price["rate"],
                    category, split)
        ledger.next_cost_id += 1
        ledger.costs.append(cost)
        self._note(ledger, by, "added", cost.id, None, cost)
        return {"id": cost.id}

    def change_cost(self, trip: Trip, by: Member, cost_id: int, body: dict) -> dict:
        ledger, cost = self._cost_to_change(trip, by, cost_id)
        before = Cost.from_dict(cost.to_dict())
        description = self._what(body["description"]) if "description" in body else None
        price = self._how_much(body) if any(key in body for key in PRICE_KEYS) else None
        paid_by = self._who_paid(by, body["paid_by"]) if "paid_by" in body else None
        if "category" in body:
            category = self._category(body["category"])
        if "split" in body:
            split = self._split(trip, body["split"])
        if description is not None:       # everything is checked: now change the cost
            cost.description = description
        if price is not None:
            cost.amount_pence, cost.foreign_amount = price["amount_pence"], price["foreign_amount"]
            cost.currency, cost.rate = price["currency"], price["rate"]
        if paid_by is not None:
            cost.paid_by = paid_by.id
        if "category" in body:
            cost.category = category
        if "split" in body:
            cost.split = split
        self._note(ledger, by, "changed", cost.id, before, cost)
        return {}

    def record_shopping(self, trip: Trip, by: Member, amount: object, cost_id: int | None) -> int:
        """The receipt of the shopping as a cost 'Shopping' paid by `by`; the same cost again if it is
        still there. Everything is checked before anything changes."""
        pence = self._pence(amount, True, "amount")
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        cost = ledger.cost(cost_id) if cost_id is not None else None
        if cost is None:
            cost = Cost(ledger.next_cost_id, "Shopping", pence, by.id, by.id, write_time(self.places.now))
            ledger.next_cost_id += 1
            ledger.costs.append(cost)
            self._note(ledger, by, "added", cost.id, None, cost)
        else:
            before = Cost.from_dict(cost.to_dict())
            cost.amount_pence, cost.foreign_amount, cost.currency, cost.rate = pence, None, None, None
            self._note(ledger, by, "changed", cost.id, before, cost)
        return cost.id

    def charge_beds(self, trip: Trip, by: Member, payer: Member, bills: list[tuple[int, str, int]],
                    earlier: list[int]) -> list[int]:
        """One cost 'Bed in <room>' for each bill (member, room, pence), split wholly to that member and paid
        by `payer`; the costs of the last charge (`earlier`) are taken away first."""
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        for cost_id in earlier:
            old = ledger.cost(cost_id)
            if old is not None:
                ledger.costs.remove(old)
                self._note(ledger, by, "deleted", old.id, old, None)
        found = []
        for member_id, room, pence in bills:
            cost = Cost(ledger.next_cost_id, f"Bed in {room}", pence, payer.id, by.id, write_time(self.places.now),
                        category="beds", split=[{"member_id": member_id, "percent": 100}])
            ledger.next_cost_id += 1
            ledger.costs.append(cost)
            self._note(ledger, by, "added", cost.id, None, cost)
            found.append(cost.id)
        return found

    def delete_cost(self, trip: Trip, by: Member, cost_id: int) -> dict:
        ledger, cost = self._cost_to_change(trip, by, cost_id)
        ledger.costs.remove(cost)
        self._note(ledger, by, "deleted", cost.id, cost, None)
        return {}

    def list_costs(self, trip: Trip, viewer: Member, category: str | None = None) -> dict:
        self._may_see(trip, viewer)
        wanted = self._category(category) if category is not None else None
        if category is not None and wanted is None:
            raise bad_request("Please say which category to list.", "category_bad")
        ledger = self._ledger(trip)
        symbol = self._symbol()
        shown = [cost for cost in ledger.costs if wanted is None or cost.category == wanted]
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
        payments = [{**p, "paid": p.get("paid", False)} for p in payments]
        return {"trip_id": trip.id, "settled": ledger.settled is not None, "pay_by": figures.get("pay_by"),
                "total_pence": figures["total_pence"], "shares": shares, "payments": payments}

    def mark_paid(self, trip: Trip, payer: Member, to: int) -> None:
        """Mark one payment made (marking twice changes nothing)."""
        ledger = self._ledger(trip)
        if ledger.settled is None:
            raise Refusal(409, "The costs of this trip are not settled yet, so there is nothing to pay.",
                          "not_settled")
        for payment in ledger.settled["payments"]:
            if payment["from"] == payer.id and payment["to"] == to:
                payment["paid"] = True
                return
        raise not_found("payment")

    def chase_late_payments(self, trip: Trip) -> None:
        """Past the pay-by date, each payment not marked paid is chased once: the payer, then the contacts."""
        ledger = self._ledger(trip)
        settled = ledger.settled
        if settled is None or not settled.get("pay_by"):
            return
        day = date.fromisoformat(settled["pay_by"])
        told = settled.setdefault("late_told", [])
        for payment in settled["payments"]:
            key = f"{payment['from']}>{payment['to']}"
            payer = self.record.member(payment["from"])
            if payment.get("paid") or key in told or payer is None:
                continue
            if self.places.now < end_of_day(day, payer, self.settings):
                continue
            told.append(key)
            details = {"amount": payment["amount"], "payee": payment["to_name"]}
            self.places.notices.append(Notice(tell.PAY_LATE, payer.id, trip.id, dict(details)))
            self.places.notices.append(Notice(tell.PAY_LATE_CONTACTS, None, trip.id,
                                              {**details, "person": payer.name}))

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
        figures["payments"] = [{**p, "paid": False} for p in figures["payments"]]
        figures["late_told"] = []
        ledger.settled = figures
        symbol = self._symbol()
        for payment in figures["payments"]:
            self.places.notices.append(Notice(tell.OWE, payment["from"], trip.id, {
                "amount": show_amount(payment["amount_pence"], symbol), "payee": payment["to_name"]}))
        return True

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
                for member_id, part in self._split_shares(cost):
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

    @staticmethod
    def _split_shares(cost: Cost) -> list[tuple[int, int]]:
        """Each member's percent of the cost, rounded; any penny over (or short) goes to the first listed
        (and on, should that leave them below nothing)."""
        shares = [percent_of(cost.amount_pence, part["percent"]) for part in cost.split]
        left = cost.amount_pence - sum(shares)
        for at in range(len(shares)):
            if left == 0:
                break
            moved = left if left > 0 else -min(-left, shares[at])
            shares[at] += moved
            left -= moved
        return [(part["member_id"], share) for part, share in zip(cost.split, shares)]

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

    def _category(self, value: object) -> str | None:
        if value is None:
            return None
        if value not in CATEGORIES:
            raise bad_request("The category must be one of: " + ", ".join(CATEGORIES) + ", or null.",
                              "category_bad")
        return value

    def _split(self, trip: Trip, given: object) -> list[dict] | None:
        """Who shares a cost unevenly, as [{"member_id", "percent"}], or None for the usual way."""
        if given is None:
            return None
        problem = "A split must list members going on the trip, each with a whole percent from 1 to 100, adding up to 100."
        if not isinstance(given, list) or not given:
            raise bad_request(problem, "split_bad")
        parts, seen = [], set()
        for item in given:
            if not isinstance(item, dict):
                raise bad_request(problem, "split_bad")
            member_id, percent = item.get("member_id"), item.get("percent")
            if (isinstance(member_id, bool) or not isinstance(member_id, int)
                    or isinstance(percent, bool) or not isinstance(percent, int) or not 1 <= percent <= 100):
                raise bad_request(problem, "split_bad")
            if member_id in seen:
                raise bad_request("A member can be listed only once in a split.", "split_bad")
            if not trip.is_going(member_id):
                raise bad_request("Everyone in a split must be going on the trip.", "split_bad")
            seen.add(member_id)
            parts.append({"member_id": member_id, "percent": percent})
        if sum(part["percent"] for part in parts) != 100:
            raise bad_request("The percentages of a split must add up to 100.", "split_bad")
        return parts

    def _what(self, description: object) -> str:
        if not isinstance(description, str) or not description.strip():
            raise bad_request("Please say what the cost was for.", "description_required")
        return description.strip()

    def _how_much(self, body: dict) -> dict:
        """What a cost came to: a plain `amount`, or `foreign_amount` with `currency` and `rate`."""
        given = [key for key in PRICE_KEYS if body.get(key) is not None]
        if not given:
            raise bad_request("Please give the amount of the cost.", "amount_required")
        if "amount" in given and len(given) > 1:
            raise bad_request("Give either the amount or the foreign amount with its currency and rate, "
                              "not both.", "amount_clash")
        if "amount" in given:
            return {"amount_pence": self._pence(body["amount"], True, "amount"),
                    "foreign_amount": None, "currency": None, "rate": None}
        if "foreign_amount" not in given or "currency" not in given:
            raise bad_request("A cost in another currency needs the foreign amount and the currency, "
                              "and the rate unless the club has one.", "foreign_incomplete")
        foreign = self._pence(body["foreign_amount"], False, "foreign_amount")
        currency = body["currency"]
        if not isinstance(currency, str) or not (currency.strip().isascii() and currency.strip().isalpha()
                                                 and len(currency.strip()) == 3):
            raise bad_request("The currency must be three letters, such as KGS.", "currency_bad")
        if "rate" not in given:
            rate = self.settings.exchange_rates.get(currency.strip().upper())
            if rate is None:
                raise bad_request(f"The club has no rate for {currency.strip().upper()}, so please give the rate.",
                                  "rate_required")
        try:
            rate = parse_rate(rate if "rate" not in given else body["rate"])
        except BadAmount as problem:
            raise bad_request(str(problem), "rate_bad")
        amount = convert(foreign, rate)
        if amount < 1:
            raise bad_request("The cost must come to more than nothing in the club's money.", "amount_bad")
        return {"amount_pence": amount, "foreign_amount": show_foreign(foreign),
                "currency": currency.strip().upper(), "rate": rate}

    def _pence(self, value: object, sign: bool, key: str) -> int:
        try:
            amount = parse_amount(value, sign)
        except BadAmount as problem:
            raise bad_request(str(problem), f"{key}_bad")
        if amount < 1:
            raise bad_request("The amount must be more than nothing.", f"{key}_bad")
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
