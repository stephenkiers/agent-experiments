"""A trip's shared costs: who may record them, who shares them, who owes whom, and when they are closed.

- Money is whole pence. A cost is divided among the people who went: every booking going counts one
  person for the member and one for their guest, and the member pays the guest's share. Someone
  who dropped out in the late window still shares costs, unless the club's settings say otherwise.
- Organisers record costs for anyone; a member who is going records their own. A member sees the
  costs and their own balance, nobody else's. Every change is kept in a record.
- Settling needs the trip to have started, freezes the figures, and mails each person who owes.

"""

from __future__ import annotations

import re
from datetime import date

from . import notices as tell
from .clock import write_time
from .ledger import Cost, Ledger
from .money import BadAmount, convert, parse_amount, parse_currency, parse_rate, show_amount
from .notices import Notice
from .places import TripPlaces
from .records import ClubRecord, Member, Trip
from .refusals import Refusal, bad_request, not_found
from .settling import Rules
from .zones import zone_of

CLUB = "club"


CATEGORIES = ("travel", "food", "beds", "other")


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
        description = self._what(body)
        amount, foreign = self._how_much(body)
        paid_by = self._who_paid(by, body.get("paid_by"))
        category = self._category(body["category"]) if "category" in body else None
        split = self._split(trip, body["split"]) if "split" in body else None
        cost = Cost(ledger.next_cost_id, description, amount, paid_by.id, by.id, write_time(self.places.now),
                    *foreign, category, split)
        ledger.next_cost_id += 1
        ledger.costs.append(cost)
        self._note(ledger, by, "added", cost.id, None, cost)
        return {"id": cost.id}

    def charge_beds(self, trip: Trip, by: Member, body: dict) -> dict:
        """One cost per person going in a priced room: the bed price times their beds, paid by `paid_by`
        and all theirs. The costs of the last charge are replaced."""
        paid_by = body.get("paid_by")
        payer = None if isinstance(paid_by, bool) or not isinstance(paid_by, int) else self.record.member(paid_by)
        if payer is None or not payer.active:
            raise bad_request("Give the member who paid, by member number, as paid_by.", "paid_by_bad")
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        for cost_id in ledger.bed_cost_ids:
            old = ledger.cost(cost_id)
            if old is not None:
                ledger.costs.remove(old)
                self._note(ledger, by, "deleted", old.id, old, None)
        ledger.bed_cost_ids = []
        hut = trip.hut
        for booking in trip.going:
            room = hut.room(hut.assigned.get(booking.member_id, "")) if hut else None
            if room is None or room.price is None:
                continue
            cost = Cost(ledger.next_cost_id, f"Bed in {room.name}", room.price * booking.seats, payer.id, by.id,
                        write_time(self.places.now), category="beds",
                        split=[{"member_id": booking.member_id, "percent": 100}])
            ledger.next_cost_id += 1
            ledger.costs.append(cost)
            ledger.bed_cost_ids.append(cost.id)
            self._note(ledger, by, "added", cost.id, None, cost)
        return {"cost_ids": list(ledger.bed_cost_ids)}

    def record_shopping(self, trip: Trip, by: Member, body: dict, cost_id: int | None) -> int:
        """The receipt of the shopping: add the `Shopping` cost paid by `by`, or change the amount of the
        one made before. The caller has been allowed as shopper, so this does not ask if they are going."""
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        amount = self._plain_amount({"amount": body.get("amount")})
        cost = ledger.cost(cost_id) if cost_id is not None else None
        if cost is None:
            cost = Cost(ledger.next_cost_id, "Shopping", amount, by.id, by.id, write_time(self.places.now))
            ledger.next_cost_id += 1
            ledger.costs.append(cost)
            self._note(ledger, by, "added", cost.id, None, cost)
        else:
            before = Cost.from_dict(cost.to_dict())
            cost.amount_pence = amount
            cost.foreign_hundredths = cost.currency = cost.rate = None
            if before.to_dict() != cost.to_dict():
                self._note(ledger, by, "changed", cost.id, before, cost)
        return cost.id

    def change_cost(self, trip: Trip, by: Member, cost_id: int, body: dict) -> dict:
        ledger, cost = self._cost_to_change(trip, by, cost_id)
        before = Cost.from_dict(cost.to_dict())
        category = self._category(body["category"]) if "category" in body else cost.category
        split = self._split(trip, body["split"]) if "split" in body else cost.split
        priced = any(key in body for key in ("amount", "foreign_amount", "currency", "rate"))
        if "description" in body or priced:
            description = self._what({"description": body.get("description", cost.description)})
            if priced:
                amount, foreign = self._how_much(body)
                cost.amount_pence = amount
                cost.foreign_hundredths, cost.currency, cost.rate = foreign
            cost.description = description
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
        self._may_see(trip, viewer)
        if category is not None:
            category = self._category(category, allow_none=False)
        ledger = self._ledger(trip)
        symbol = self._symbol()
        shown = [cost for cost in ledger.costs if category is None or cost.category == category]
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
        shares = figures["shares"]
        symbol = self._symbol()
        payments = [{**p, "amount": show_amount(p["amount_pence"], symbol)} for p in figures["payments"]]
        if not viewer.organiser:
            shares = [share for share in shares if share["member_id"] == viewer.id]
            payments = [p for p in payments if viewer.id in (p["from"], p["to"])]
        if not viewer.organiser:
            payments = [{**p, "from_name": self._seen_name(p["from"]), "to_name": self._seen_name(p["to"])}
                        for p in payments]
        payments = [{**p, "paid": bool(p.get("paid", False))} for p in payments]
        return {"trip_id": trip.id, "settled": ledger.settled is not None,
                "total_pence": figures["total_pence"], "pay_by": figures.get("pay_by"),
                "shares": shares, "payments": payments}

    def settle(self, trip: Trip, body: dict | None = None) -> bool:
        """Freeze the figures and tell each person who owes. False when it was already settled."""
        pay_by = self._pay_by(body)
        ledger = self._ledger(trip, create=True)
        if ledger.settled is not None:
            return False
        if not trip.has_started(self.places.now):
            raise Refusal(409, "This trip has not started yet, so its accounts cannot be settled.",
                          "trip_not_started")
        figures = self._work_out(trip, ledger)
        figures["pay_by"] = pay_by
        figures["payments"] = [{**p, "paid": False} for p in figures["payments"]]
        ledger.settled = figures
        symbol = self._symbol()
        for payment in figures["payments"]:
            self.places.notices.append(Notice(tell.OWE, payment["from"], trip.id, {
                "amount": show_amount(payment["amount_pence"], symbol), "payee": payment["to_name"]}))
        return True

    @staticmethod
    def _pay_by(body: dict | None) -> str | None:
        if body is None:
            return None
        if not isinstance(body, dict):
            raise bad_request("The request must be a JSON object.", "body_bad")
        given = body.get("pay_by")
        if given is None:
            return None
        bad = "The pay-by date must be a date written YYYY-MM-DD, such as 2027-06-30."
        if not isinstance(given, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", given):
            raise bad_request(bad, "pay_by_bad")
        try:
            date.fromisoformat(given)
        except ValueError:
            raise bad_request(bad, "pay_by_bad")
        return given

    def mark_paid(self, trip: Trip, by: Member, body: dict | None) -> bool:
        """Mark a payment as made. True when this changed anything."""
        if not isinstance(body, dict):
            raise bad_request("The request must be a JSON object.", "body_bad")
        ids = {"to": body.get("to"), "from": body.get("from", by.id)}
        for value in ids.values():
            if isinstance(value, bool) or not isinstance(value, int):
                raise bad_request("Please give \"to\" (and \"from\", if any) as member numbers.", "member_bad")
        if ids["from"] != by.id and not by.organiser:
            raise Refusal(403, "Only an organiser can mark someone else's payment.", "organiser_only")
        ledger = self._ledger(trip)
        if ledger.settled is None:
            raise Refusal(409, "The costs of this trip are not settled yet.", "not_settled")
        for payment in ledger.settled["payments"]:
            if payment["from"] == ids["from"] and payment["to"] == ids["to"]:
                if payment.get("paid"):
                    return False
                payment["paid"] = True
                return True
        raise not_found("payment")

    def tell_late_payers(self, trip: Trip) -> None:
        """Once per settlement, a member whose pay-by date is over with a payment unpaid is told, and
        so are the trip's contacts. The date is over once it is past on the member's own calendar."""
        ledger = self.record.ledgers.get(trip.id)
        if ledger is None or ledger.settled is None or not ledger.settled.get("pay_by"):
            return
        settled = ledger.settled
        pay_by = date.fromisoformat(settled["pay_by"])
        told = settled.setdefault("late_told", [])
        symbol = self._symbol()
        for debtor in dict.fromkeys(p["from"] for p in settled["payments"]):
            if debtor in told:
                continue
            member = self.record.member(debtor)
            zone = zone_of(member, self.settings.zone)
            if self.places.now.astimezone(zone).date() <= pay_by:
                continue
            unpaid = [p for p in settled["payments"] if p["from"] == debtor and not p.get("paid")]
            if not unpaid:
                continue
            told.append(debtor)
            names = [p["to_name"] for p in unpaid]
            details = {"amount": show_amount(sum(p["amount_pence"] for p in unpaid), symbol),
                       "payee": " and ".join(names), "pay_by": settled["pay_by"]}
            self.places.notices.append(Notice(tell.PAY_LATE, debtor, trip.id, dict(details)))
            self.places.notices.append(Notice(tell.PAY_LATE_CONTACTS, debtor, trip.id, dict(details),
                                              to_contacts=True))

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
            if not people:
                continue
            if cost.split is not None:
                for member_id, part in _split_parts(cost):
                    owes[member_id] = owes.get(member_id, 0) + part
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

    def _split(self, trip: Trip, given) -> list[dict] | None:
        if given is None:
            return None
        bad = "The split must list each member going, once, with a whole percent from 1 to 100, adding up to 100."
        if not isinstance(given, list) or not given:
            raise bad_request(bad, "split_bad")
        parts, seen = [], set()
        for item in given:
            if not isinstance(item, dict):
                raise bad_request(bad, "split_bad")
            member_id, percent = item.get("member_id"), item.get("percent")
            if any(isinstance(v, bool) or not isinstance(v, int) for v in (member_id, percent)):
                raise bad_request(bad, "split_bad")
            if not 1 <= percent <= 100 or member_id in seen:
                raise bad_request(bad, "split_bad")
            if not trip.is_going(member_id):
                raise bad_request("Everyone in the split must be going on this trip.", "split_not_going")
            seen.add(member_id)
            parts.append({"member_id": member_id, "percent": percent})
        if sum(part["percent"] for part in parts) != 100:
            raise bad_request(bad, "split_bad")
        return parts

    def _category(self, given, allow_none: bool = True) -> str | None:
        if given is None and allow_none:
            return None
        if not isinstance(given, str) or given not in CATEGORIES:
            raise bad_request("The category must be one of travel, food, beds or other.", "category_bad")
        return given

    def _what(self, body: dict) -> str:
        description = body.get("description")
        if not isinstance(description, str) or not description.strip():
            raise bad_request("Please say what the cost was for.", "description_required")
        return description.strip()

    def _how_much(self, body: dict) -> tuple[int, tuple[int | None, str | None, str | None]]:
        """Pence, and the foreign figures (all None for an ordinary cost)."""
        names = ("foreign_amount", "currency", "rate")
        given = [body.get(name) is not None for name in names]
        if given == [True, True, False] and body.get("amount") is None:
            body = self._with_club_rate(body)
            given = [True, True, True]
        if any(given):
            if body.get("amount") is not None:
                raise bad_request("Give either an amount or a foreign amount with its currency and rate, "
                                  "not both.", "amount_and_foreign")
            if not all(given):
                raise bad_request("A foreign amount needs all three of foreign_amount, currency and rate.",
                                  "foreign_incomplete")
            try:
                hundredths = parse_amount(body["foreign_amount"])
                currency = parse_currency(body["currency"])
                rate, text = parse_rate(body["rate"])
            except BadAmount as problem:
                raise bad_request(str(problem), "foreign_bad")
            pence = convert(hundredths, rate)
            if hundredths < 1 or pence < 1:
                raise bad_request("The amount must be more than nothing.", "amount_bad")
            return pence, (hundredths, currency, text)
        return self._plain_amount(body), (None, None, None)

    def _with_club_rate(self, body: dict) -> dict:
        """A foreign cost sent without a rate takes the club's rate for its currency."""
        try:
            currency = parse_currency(body["currency"])
        except BadAmount as problem:
            raise bad_request(str(problem), "foreign_bad")
        rate = self.settings.exchange_rates.get(currency)
        if rate is None:
            raise bad_request(f"There is no club rate for {currency}, so please give the rate.",
                              "foreign_incomplete")
        return {**body, "rate": rate}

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
            "foreign_amount": cost.foreign_amount(), "currency": cost.currency, "rate": cost.rate,
            "category": cost.category,
            "split": [dict(part) for part in cost.split] if cost.split is not None else None}


def _split_parts(cost: Cost) -> list[tuple[int, int]]:
    """Pence owed by each member of an uneven split; whole pence, any left over to the first listed."""
    parts = [cost.amount_pence * part["percent"] // 100 for part in cost.split]
    parts[0] += cost.amount_pence - sum(parts)
    return [(part["member_id"], pence) for part, pence in zip(cost.split, parts)]
