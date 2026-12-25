"""A trip's shared costs: who may record them, who shares them, who owes whom, and when they are closed.

- Money is whole pence. A cost is divided among the people who went: every booking going counts one
  person for the member and one for their guest, and the member pays the guest's share. Someone
  who dropped out in the late window still shares costs, unless the club's settings say otherwise.
- A cost paid in another currency is kept with what was paid and the rate; its pence are worked
  out from them when they are given, and everything else uses the pence. Without a rate, the club's
  rate from its settings is used; the cost keeps it, whatever the setting says later.
- A cost may instead be split by percent among named members who are going. Only they share it, and
  a guest takes no part; pennies left over go to the first named. The split stands until it is
  changed, even if one of them later drops out. The usual way of sharing, and any swapped-in cost
  splitter, do not apply to it.
- A cost may have a category, which only affects the totals shown with the costs, not who owes what.
- Organisers record costs for anyone; a member who is going records their own. A member sees the
  costs and their own balance, nobody else's. Every change is kept in a record.
- Settling needs the trip to have started, freezes the figures, and mails each person who owes.
  It may give a date to pay by (see pay_watch.py). Payments are marked paid by whoever owes them, or
  by an organiser. Reopening forgets the date and the marks.

"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from fractions import Fraction

from . import notices as tell
from .clock import write_time
from .budget_watch import budget_figures
from .ledger import CATEGORIES, Cost, Ledger
from .money import BadAmount, convert, parse_amount, parse_currency, parse_rate, round_pence, show_amount
from .notices import Notice
from .parts import left as part_left, with_parts
from .places import TripPlaces
from .records import Car, ClubRecord, Member, Trip
from .refusals import Refusal, bad_request, not_found
from .settings import is_fund_percent
from .settling import Rules

CLUB = "club"
UNCATEGORISED = "uncategorised"
FOREIGN = ("foreign_amount", "currency", "rate")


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
        money = self._how_much(body)
        paid_by = self._who_paid(by, body.get("paid_by"))
        category = self._category(body.get("category"))
        split = self._split(trip, body.get("split"))
        shared_by = self._shared_by(trip, body.get("shared_by"))
        if split is not None and shared_by is not None:
            raise bad_request("Please give either a split or shared_by, not both.", "shared_by_bad")
        cost = Cost(id=ledger.next_cost_id, description=description, paid_by=paid_by.id, entered_by=by.id,
                    at=write_time(self.places.now), category=category, split=split,
                    shared_by=shared_by, **money)
        ledger.next_cost_id += 1
        ledger.costs.append(cost)
        self._note(ledger, by, "added", cost.id, None, cost)
        return {"id": cost.id}

    def record_lost_kit(self, trip: Trip, by: Member, owner: Member, name: str, pence: int, payer: Member) -> int:
        """One cost for kit that will not come back, paid by `payer` and owed wholly by `owner`."""
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        cost = Cost(id=ledger.next_cost_id, description=f"Lost: {name}", amount_pence=pence, paid_by=payer.id,
                    entered_by=by.id, at=write_time(self.places.now), category="other",
                    split=[{"member_id": owner.id, "percent": 100}])
        ledger.next_cost_id += 1
        ledger.costs.append(cost)
        self._note(ledger, by, "added", cost.id, None, cost)
        return cost.id

    def charge_beds(self, trip: Trip, by: Member, paid_by: object) -> list[int]:
        """One cost per booking going whose room has a price, owed wholly by that member. The costs
        from the last charge are taken away first. Returns the new ids."""
        self._refuse_if_settled(self._ledger(trip))
        payer = None
        if isinstance(paid_by, int) and not isinstance(paid_by, bool):
            payer = self.record.member(paid_by)
        if payer is None or not payer.active:
            raise bad_request("Please give the member number of the person who paid for the beds.",
                              "paid_by_bad")
        ledger = self._ledger(trip, create=True)
        for old in [cost for cost in ledger.costs if cost.bed_charge]:
            ledger.costs.remove(old)
            self._note(ledger, by, "deleted", old.id, old, None)
        made = []
        for booking in trip.going:
            room = trip.hut.room(trip.hut.assigned.get(booking.member_id, "")) if trip.hut else None
            if room is None or room.price_pence is None:
                continue
            cost = Cost(id=ledger.next_cost_id, description=f"Bed in {room.name}",
                        amount_pence=room.price_pence * booking.seats, paid_by=payer.id, entered_by=by.id,
                        at=write_time(self.places.now), category="beds",
                        split=[{"member_id": booking.member_id, "percent": 100}], bed_charge=True)
            ledger.next_cost_id += 1
            ledger.costs.append(cost)
            self._note(ledger, by, "added", cost.id, None, cost)
            made.append(cost.id)
        return made

    def record_shopping(self, trip: Trip, by: Member, cost_id: int | None, amount: object) -> int:
        """The shopping receipt as a cost: changes the amount of cost `cost_id`, or makes a new one
        paid by `by` if there is none. Returns its id. The caller has already decided that `by`
        may do the shopping, so the usual rules on who may record or change a cost do not apply."""
        self._refuse_if_settled(self._ledger(trip))
        money = self._how_much({"amount": amount})  # before anything is created or changed
        ledger = self._ledger(trip, create=True)
        cost = None if cost_id is None else ledger.cost(cost_id)
        if cost is None:
            cost = Cost(id=ledger.next_cost_id, description="Shopping", paid_by=by.id, entered_by=by.id,
                        at=write_time(self.places.now), **money)
            ledger.next_cost_id += 1
            ledger.costs.append(cost)
            self._note(ledger, by, "added", cost.id, None, cost)
        else:
            before = Cost.from_dict(cost.to_dict())
            for name, value in money.items():
                setattr(cost, name, value)
            self._note(ledger, by, "changed", cost.id, before, cost)
        return cost.id

    def record_fuel(self, trip: Trip, car: Car, by: Member, driver: Member | None, body: dict) -> int:
        """The petrol for `car` as a cost paid by its driver and shared by the people in it now.
        Doing it again changes that cost; a new one is made if it has been deleted. Returns its id."""
        self._refuse_if_settled(self._ledger(trip))
        money = self._fuel_money(body)
        ledger = self._ledger(trip, create=True)
        shared_by = [car.driver_id, *car.riders]
        cost = None if car.fuel_cost_id is None else ledger.cost(car.fuel_cost_id)
        if cost is None:
            cost = Cost(id=ledger.next_cost_id, description="Fuel", paid_by=car.driver_id, entered_by=by.id,
                        at=write_time(self.places.now), category="travel", shared_by=shared_by, **money)
            ledger.next_cost_id += 1
            ledger.costs.append(cost)
            self._note(ledger, by, "added", cost.id, None, cost)
            car.fuel_cost_id = cost.id
        else:
            before = Cost.from_dict(cost.to_dict())
            for name, value in {**money, "shared_by": shared_by, "split": None}.items():
                setattr(cost, name, value)
            self._note(ledger, by, "changed", cost.id, before, cost)
        return cost.id

    def _fuel_money(self, body: dict) -> dict:
        has_amount, has_miles = body.get("amount") is not None, body.get("miles") is not None
        if has_amount == has_miles:
            raise bad_request("Please give either the amount or the miles, not both and not neither.",
                              "fuel_bad")
        if has_amount:
            return self._how_much({"amount": body["amount"]})
        miles = body["miles"]
        wrong = "The miles must be a number above 0 with at most one figure after the point."
        if isinstance(miles, bool) or not isinstance(miles, (int, float)):
            raise bad_request(wrong, "miles_bad")
        try:
            exact = Decimal(repr(miles))
            valid = exact.is_finite() and exact > 0 and exact.as_tuple().exponent >= -1
        except ArithmeticError:
            valid = False
        if not valid:
            raise bad_request(wrong, "miles_bad")
        rate = self.settings.mileage_rate
        if rate is None:
            raise bad_request("The club has no mileage rate, so please give the amount.", "no_mileage_rate")
        pence = round_pence(Fraction(exact) * Fraction(rate) * 100)  # the rate is in pounds
        if pence < 1:
            raise bad_request("Those miles come to less than a penny.", "miles_bad")
        return {"amount_pence": pence, **dict.fromkeys(FOREIGN)}

    def club_fund(self, trip: Trip, by: Member, body: dict) -> dict:
        """The club fund as a cost: a percent of the trip's other costs, paid by `held_by`. Doing it
        again changes that cost; a new one is made if it has been deleted."""
        percent = body.get("percent")
        if percent is None:
            percent = self.settings.fund_percent
        if percent is None:
            raise bad_request("The club has no fund percent, so please give the percent.", "percent_bad")
        if not is_fund_percent(percent):
            raise bad_request("The percent must be a number above 0 and up to 100, with at most one "
                              "figure after the point.", "percent_bad")
        left_out = body.get("leave_out")
        if left_out is None:
            left_out = []
        if not isinstance(left_out, list) or not all(isinstance(name, str) and name in CATEGORIES
                                                     for name in left_out):
            raise bad_request(f"leave_out must be a list of categories: {', '.join(CATEGORIES)}.",
                              "leave_out_bad")
        holder_id = body.get("held_by")
        holder = None
        if isinstance(holder_id, int) and not isinstance(holder_id, bool):
            holder = self.record.member(holder_id)
        if holder is None or not holder.active:
            raise bad_request("Please give the member number of the member who holds the fund.", "held_by_bad")
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        counted = sum(cost.amount_pence for cost in ledger.costs
                      if cost.fund_percent is None and cost.category not in left_out)
        pence = round_pence(Fraction(counted) * Fraction(Decimal(repr(percent))) / 100)
        if pence < 1:
            raise Refusal(409, "That percent of the costs comes to less than a penny.", "fund_too_small")
        cost = next((c for c in ledger.costs if c.fund_percent is not None), None)
        if cost is None:
            cost = Cost(id=ledger.next_cost_id, description="Club fund", amount_pence=pence,
                        paid_by=holder.id, entered_by=by.id, at=write_time(self.places.now),
                        category="other", fund_percent=percent)
            ledger.next_cost_id += 1
            ledger.costs.append(cost)
            self._note(ledger, by, "added", cost.id, None, cost)
        else:
            before = Cost.from_dict(cost.to_dict())
            for name, value in {"description": "Club fund", "amount_pence": pence, "paid_by": holder.id,
                                "category": "other", "split": None, "shared_by": None,
                                "fund_percent": percent, **dict.fromkeys(FOREIGN)}.items():
                setattr(cost, name, value)
            self._note(ledger, by, "changed", cost.id, before, cost)
        return {"cost_id": cost.id, "amount_pence": pence}

    def change_cost(self, trip: Trip, by: Member, cost_id: int, body: dict) -> dict:
        ledger, cost = self._cost_to_change(trip, by, cost_id)
        before = Cost.from_dict(cost.to_dict())
        changes: dict = {}
        if "description" in body:
            changes["description"] = self._what(body["description"])
        if "amount" in body or any(body.get(name) is not None for name in FOREIGN):
            changes.update(self._how_much(body, cost))
            changes["fund_percent"] = None  # changed by hand: an ordinary cost now
        if "paid_by" in body:
            changes["paid_by"] = self._who_paid(by, body["paid_by"]).id
        if "category" in body:
            changes["category"] = self._category(body["category"])
        if "split" in body:
            changes["split"] = self._split(trip, body["split"])
        if "shared_by" in body:
            changes["shared_by"] = self._shared_by(trip, body["shared_by"])
        if "split" in body and "shared_by" in body:
            if changes["split"] is not None and changes["shared_by"] is not None:
                raise bad_request("Please give either a split or shared_by, not both.", "shared_by_bad")
        elif "split" in body:
            changes["shared_by"] = None
        elif "shared_by" in body:
            changes["split"] = None
        for name, value in changes.items():  # only once everything has been accepted
            setattr(cost, name, value)
        self._note(ledger, by, "changed", cost.id, before, cost)
        return {}

    def delete_cost(self, trip: Trip, by: Member, cost_id: int) -> dict:
        ledger, cost = self._cost_to_change(trip, by, cost_id)
        ledger.costs.remove(cost)
        self._note(ledger, by, "deleted", cost.id, cost, None)
        return {}

    def list_costs(self, trip: Trip, viewer: Member, wanted: list[str] | None = None) -> dict:
        """`wanted` is the values of `?category=`, or None to list every cost."""
        self._may_see(trip, viewer)
        if wanted is not None and (len(wanted) != 1 or wanted[0] not in CATEGORIES):
            raise bad_request(f"Please ask for one category: {', '.join(CATEGORIES)}.", "category_bad")
        ledger = self._ledger(trip)
        symbol = self._symbol()
        listed = [cost for cost in ledger.costs if wanted is None or cost.category == wanted[0]]
        totals: dict[str, int] = {}
        for cost in ledger.costs:
            name = cost.category or UNCATEGORISED
            totals[name] = totals.get(name, 0) + cost.amount_pence
        return {"trip_id": trip.id, "settled": ledger.settled is not None,
                "budget": budget_figures(trip, ledger),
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
        # Names are the members' names now, also on accounts settled before.
        shares = [{**s, "name": self._name(s["member_id"]), "late_dropout": s.get("late_dropout", False)} for s in figures["shares"]]
        payments = [{**with_parts(p), "from_name": self._name(p["from"]), "to_name": self._name(p["to"])}
                    for p in figures["payments"]]
        if not viewer.organiser:
            shares = [share for share in shares if share["member_id"] == viewer.id]
            payments = [p for p in payments if viewer.id in (p["from"], p["to"])]
        if not viewer.organiser:
            payments = [{**p, "from_name": self._name_seen_by(p["from"], viewer),
                         "to_name": self._name_seen_by(p["to"], viewer)}
                        for p in payments]
        return {"trip_id": trip.id, "settled": ledger.settled is not None, "pay_by": figures.get("pay_by"),
                "total_pence": figures["total_pence"], "shares": shares,
                "payments": [dict(p) for p in payments]}

    def settle(self, trip: Trip, body: dict) -> bool:
        """Freeze the figures and tell each person who owes. False when it was already settled."""
        pay_by = _pay_by(body.get("pay_by"))
        ledger = self._ledger(trip, create=True)
        if ledger.settled is not None:
            return False
        if not trip.has_started(self.places.now):
            raise Refusal(409, "This trip has not started yet, so its accounts cannot be settled.",
                          "trip_not_started")
        figures = self._work_out(trip, ledger)
        ledger.settled = {**figures, "pay_by": pay_by.isoformat() if pay_by else None}
        by_then = f" by {date_text(pay_by)}" if pay_by else ""
        symbol = self._symbol()
        for payment in figures["payments"]:
            payee = self._name_seen_by(payment["to"], self.places.record.member(payment["from"]))
            self.places.notices.append(Notice(tell.OWE, payment["from"], trip.id, {
                "amount": show_amount(payment["amount_pence"], symbol), "payee": payee, "by_then": by_then}))
        return True

    def reopen(self, trip: Trip) -> bool:
        ledger = self._ledger(trip)
        if ledger.settled is None:
            return False
        ledger.settled = None
        return True

    def mark_paid(self, trip: Trip, by: Member, body: dict) -> int | None:
        """Mark a payment, or a part of it, as made, or take the last part back. Returns whose payment
        it was if this changed it, otherwise None."""
        payer, payee = body.get("from"), body.get("to")
        if payer is None:
            payer = by.id
        if not all(isinstance(n, int) and not isinstance(n, bool) for n in (payer, payee)):
            raise bad_request("Please give the member numbers of the people in the payment.", "payment_bad")
        undo = body.get("undo")
        if undo is not None and not isinstance(undo, bool):
            raise bad_request("undo must be true or false.", "undo_bad")
        if undo and body.get("amount") is not None:
            raise bad_request("Please give either an amount or undo, not both.", "undo_amount")
        if payer != by.id and not by.organiser:
            raise Refusal(403, "You can only mark your own payments as paid.", "not_your_payment")
        settled = self._ledger(trip).settled
        if settled is None:
            raise Refusal(409, "The accounts for this trip are not settled yet.", "accounts_not_settled")
        found = [p for p in settled["payments"] if (p["from"], p["to"]) == (payer, payee)]
        if not found:
            raise not_found("payment")
        if undo:
            return self._take_back(found, payer)
        if body.get("amount") is not None:
            pence = self._read(parse_amount, body["amount"], "amount_bad")
            if pence < 1:
                raise bad_request("The amount must be more than nothing.", "amount_bad")
            open_ones = [p for p in found if not p["paid"]]
            if not open_ones:
                raise Refusal(409, "That payment is already paid.", "already_paid")
            payment = open_ones[0]
            if pence > part_left(payment):
                raise bad_request("That is more than is left to pay.", "amount_too_much")
            payment.setdefault("parts", []).append({"amount_pence": pence, "at": write_time(self.places.now)})
            payment["paid"] = part_left(payment) == 0
            self._tell_part(trip, payment, pence)
            return payer
        changed = not all(p["paid"] for p in found)
        for payment in found:
            if not payment["paid"]:
                payment["paid"] = True
                payment["closed"] = True
        return payer if changed else None

    def _take_back(self, found: list[dict], payer: int) -> int:
        for payment in reversed(found):
            if payment.get("parts") and not payment.get("closed"):
                payment["parts"].pop()
                payment["paid"] = False
                return payer
        raise Refusal(409, "There is no part of that payment to take back.", "no_part")

    def _tell_part(self, trip: Trip, payment: dict, pence: int) -> None:
        payee = self.record.member(payment["to"])
        if payee is None:
            return
        symbol = self._symbol()
        self.places.notices.append(Notice(tell.PART_PAID, payee.id, trip.id, {
            "payer": self._name_seen_by(payment["from"], payee), "paid": show_amount(pence, symbol),
            "still": show_amount(part_left(payment), symbol)}))

    # ----- the sums ----------------------------------------------------------------------------------

    def _groups(self, trip: Trip, ledger: Ledger) -> list[tuple[int, int, bool]]:
        """(member, heads, late) in sign-up order: those going, and, if the club says they still pay,
        those who dropped out in the late window, who keep their place in that order."""
        groups: list[tuple[int, int, bool]] = [(booking.member_id, booking.seats, False)
                                               for booking in trip.going]
        if self._late_drop_outs_pay():
            for drop in ledger.late_drops:
                if trip.is_going(drop["member_id"]):
                    continue
                before = [at for at, (member_id, _, _) in enumerate(groups)
                          if member_id in drop.get("ahead", [])]
                groups.insert(max(before) + 1 if before else 0, (drop["member_id"], drop["heads"], True))
        return groups

    def people_sharing(self, trip: Trip, ledger: Ledger) -> list[int]:
        """One entry per person who went, in the order they signed up: a member, then their guest.
        Those who dropped out in the late window, if the club says they still pay, keep their place
        in that order."""
        return [member_id for member_id, heads, _ in self._groups(trip, ledger) for _ in range(heads)]

    def _divide(self, amount: int, heads: list[int]) -> list[int]:
        parts = self.rules.split(amount, list(heads))
        if (not isinstance(parts, list) or len(parts) != len(heads) or sum(parts) != amount
                or any(isinstance(part, bool) or not isinstance(part, int) for part in parts)):
            raise RuntimeError("the cost splitter did not divide the cost exactly")
        return parts

    def _usual_shares(self, amount: int, groups: list[tuple[int, int, bool]]) -> list[tuple[int, int]]:
        """(member, part) for each head of a cost shared the usual way."""
        heads = [member_id for member_id, count, _ in groups for _ in range(count)]
        percent = self.settings.late_dropout_percent
        late = {member_id for member_id, _, is_late in groups if is_late}
        going = [member_id for member_id in heads if member_id not in late]
        if percent == 100 or not late or not going:
            return list(zip(heads, self._divide(amount, heads)))
        today = self._divide(amount, heads)
        parts: list[tuple[int, int]] = []
        kept = 0
        for member_id, part in zip(heads, today):
            if member_id in late:
                pays = (part * percent * 2 + 100) // 200  # half a penny rounds up
                kept += pays
                parts.append((member_id, pays))
        rest = self._divide(amount - kept, going)
        return parts + list(zip(going, rest))

    def _late_ones(self, trip: Trip, ledger: Ledger) -> set[int]:
        return {member_id for member_id, _, is_late in self._groups(trip, ledger) if is_late}

    def _heads_of(self, trip: Trip, shared_by: list[int]) -> list[int]:
        """The heads of a cost shared by some: those going, in sign-up order, a member once for each
        seat; then those no longer going, one head each, in the order listed."""
        going = [booking for booking in trip.going if booking.member_id in shared_by]
        gone = [member_id for member_id in shared_by if not trip.is_going(member_id)]
        return [b.member_id for b in going for _ in range(b.seats)] + gone

    def _work_out(self, trip: Trip, ledger: Ledger) -> dict:
        groups = self._groups(trip, ledger)
        late_ones = self._late_ones(trip, ledger)
        owes: dict[int, int] = {}
        paid: dict[int, int] = {}
        for cost in ledger.costs:
            paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
            if cost.split is not None:
                for member_id, part in _by_percent(cost.amount_pence, cost.split):
                    owes[member_id] = owes.get(member_id, 0) + part
                continue
            if cost.shared_by is None:
                for person, part in self._usual_shares(cost.amount_pence, groups):
                    if part == 0 and person in late_ones and self.settings.late_dropout_percent < 100:
                        continue  # owing nothing, they are not in the settlement for this
                    owes[person] = owes.get(person, 0) + part
                continue
            heads = self._heads_of(trip, cost.shared_by)
            if not heads:
                continue
            for person, part in zip(heads, self._divide(cost.amount_pence, heads)):
                owes[person] = owes.get(person, 0) + part
        for member_id, deposit in ledger.deposits.items():  # money already passed on to the holder
            if deposit["held_by"] != member_id:
                paid[member_id] = paid.get(member_id, 0) + deposit["amount_pence"]
                paid[deposit["held_by"]] = paid.get(deposit["held_by"], 0) - deposit["amount_pence"]
        shares = [{"member_id": member_id, "name": self._name(member_id),
                   "owes_pence": owes.get(member_id, 0), "paid_pence": paid.get(member_id, 0),
                   "balance_pence": paid.get(member_id, 0) - owes.get(member_id, 0),
                   "late_dropout": member_id in late_ones}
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
                 "amount": show_amount(p["amount_pence"], symbol), "paid": False, "parts": []}
                for p in planned]

    # ----- who may do what ---------------------------------------------------------------------------

    def _may_see(self, trip: Trip, viewer: Member) -> None:
        """Organisers, people going, and a late drop-out the club still charges, and anyone a cost is
        split with (they share the costs)."""
        if viewer.organiser or trip.is_going(viewer.id):
            return
        if self._late_drop_outs_pay() and any(
                d["member_id"] == viewer.id for d in self._ledger(trip).late_drops):
            return
        if any(part["member_id"] == viewer.id
               for cost in self._ledger(trip).costs for part in cost.split or []):
            return
        if any(viewer.id in (cost.shared_by or []) for cost in self._ledger(trip).costs):
            return
        if any(viewer.id in (member_id, deposit["held_by"])
               for member_id, deposit in self._ledger(trip).deposits.items()):
            return  # paid a deposit, or holds one: they are in the settlement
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

    def _category(self, given: object) -> str | None:
        if given is not None and given not in CATEGORIES:
            raise bad_request(f"The category must be one of {', '.join(CATEGORIES)}, or left empty.",
                              "category_bad")
        return given

    def _split(self, trip: Trip, given: object) -> list[dict] | None:
        if given is None:
            return None

        def refuse(message: str) -> Refusal:
            return bad_request(message, "split_bad")

        def whole(value: object) -> bool:
            return isinstance(value, int) and not isinstance(value, bool)

        if not isinstance(given, list) or not all(
                isinstance(part, dict) and set(part) == {"member_id", "percent"}
                and whole(part["member_id"]) for part in given):
            raise refuse("The split must be a list of member numbers, each with a percent.")
        if not all(whole(part["percent"]) and 1 <= part["percent"] <= 100 for part in given):
            raise refuse("Each percent must be a whole number from 1 to 100.")
        if sum(part["percent"] for part in given) != 100:
            raise refuse("The percents must add up to 100.")
        if len({part["member_id"] for part in given}) != len(given):
            raise refuse("Each member can only be listed once in the split.")
        if not all(trip.is_going(part["member_id"]) for part in given):
            raise refuse("Everyone in the split must be going on the trip.")
        return [{"member_id": part["member_id"], "percent": part["percent"]} for part in given]

    def _shared_by(self, trip: Trip, given: object) -> list[int] | None:
        if given is None:
            return None
        message = "shared_by must be a list of member numbers of people going on the trip, none twice."
        if (not isinstance(given, list) or not given
                or not all(isinstance(m, int) and not isinstance(m, bool) for m in given)
                or len(set(given)) != len(given)
                or not all(trip.is_going(m) for m in given)):
            raise bad_request(message, "shared_by_bad")
        return list(given)

    def _how_much(self, body: dict, recorded: Cost | None = None) -> dict:
        """The money fields of a cost: from `amount`, or from the FOREIGN fields. With no rate given,
        a `recorded` cost staying in its currency keeps its rate; otherwise the club's rate is used."""
        given = [name for name in FOREIGN if body.get(name) is not None]
        if not given:
            if body.get("amount") is None:
                raise bad_request("Please give the amount of the cost.", "amount_required")
            pence, foreign = self._read(parse_amount, body["amount"], "amount_bad"), dict.fromkeys(FOREIGN)
        else:
            if body.get("amount") is not None:
                raise bad_request("Please give either an amount or a foreign amount, not both.", "amount_bad")
            if body.get("foreign_amount") is None or body.get("currency") is None:
                raise bad_request("For another currency, please give the foreign amount and the currency "
                                  "together.", "foreign_incomplete")
            paid = self._read(parse_amount, body["foreign_amount"], "foreign_amount_bad")
            currency = self._read(parse_currency, body["currency"], "currency_bad")
            if body.get("rate") is not None:
                rate = self._read(parse_rate, body["rate"], "rate_bad")
            elif recorded is not None and recorded.currency == currency:
                rate = recorded.rate
            else:
                rate = self._club_rate(currency)
            foreign = {"foreign_amount": f"{paid // 100}.{paid % 100:02d}", "currency": currency,
                       "rate": rate}
            pence = convert(paid, foreign["rate"])
        if pence < 1:
            raise bad_request("The amount must be more than nothing.", "amount_bad")
        return {"amount_pence": pence, **foreign}

    def _club_rate(self, currency: str) -> str:
        rate = self.settings.exchange_rates.get(currency)
        if rate is None:
            raise bad_request(f"The club has no rate for {currency}, so please give the rate with the cost.",
                              "rate_required")
        return rate

    def _read(self, parse, value: object, code: str):
        try:
            return parse(value)
        except BadAmount as problem:
            raise bad_request(str(problem), code)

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
        name = self._name_seen_by(cost.paid_by, viewer)
        return {**cost.to_dict(), "fund_percent": cost.fund_percent, "amount": show_amount(cost.amount_pence, symbol), "paid_by_name": name}

    def _name_seen_by(self, member_id: int, reader: Member | None) -> str:
        member = self.record.member(member_id)
        return member.name_seen_by(reader) if member else "Former member"

    def _name(self, member_id: int) -> str:
        member = self.record.member(member_id)
        return member.shown_name if member else "Former member"

    def _symbol(self) -> str:
        return self.settings.currency_symbol

    def _late_drop_outs_pay(self) -> bool:
        return self.settings.late_dropout_pays


def date_text(day: date) -> str:
    """A date as a member reads it in a mail: 'Saturday 1 May 2027'."""
    return f"{day:%A} {day.day} {day:%B %Y}"


def _pay_by(given: object) -> date | None:
    if given is None:
        return None
    if isinstance(given, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", given, re.ASCII):
        try:
            return date.fromisoformat(given)
        except ValueError:
            pass
    raise bad_request("The date to pay by must be a date such as 2027-06-01.", "pay_by_bad")


def _by_percent(amount_pence: int, split: list[dict]) -> list[tuple[int, int]]:
    """(member_id, pence) for each part: rounded down, with what is left over going to the first."""
    parts = [round_pence(Fraction(amount_pence * part["percent"], 100)) for part in split]
    parts[0] += amount_pence - sum(parts)
    return [(part["member_id"], pence) for part, pence in zip(split, parts)]


def _as_seen(cost: Cost | None) -> dict | None:
    if cost is None:
        return None
    seen = {"description": cost.description, "amount_pence": cost.amount_pence, "paid_by": cost.paid_by}
    if cost.currency is not None:
        seen.update({name: getattr(cost, name) for name in FOREIGN})
    if cost.category is not None:
        seen["category"] = cost.category
    if cost.split is not None:
        seen["split"] = [dict(part) for part in cost.split]
    if cost.shared_by is not None:
        seen["shared_by"] = list(cost.shared_by)
    if cost.fund_percent is not None:
        seen["fund_percent"] = cost.fund_percent
    return seen
