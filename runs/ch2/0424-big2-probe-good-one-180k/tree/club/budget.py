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
from .clock import trip_date_in, write_time
from .ledger import Cost, Ledger
import re
from fractions import Fraction

from .money import BadAmount, parse_amount, parse_rate, pence_of, show_amount, whole_or_tenth_percent
from .notices import Notice
from .places import TripPlaces
from .records import ClubRecord, Member, Trip
from .refusals import Refusal, bad_request, not_found, organisers_only
from .settling import Rules

CLUB = "club"
FOREIGN_KEYS = ("foreign_amount", "currency", "rate")
CATEGORIES = ("travel", "food", "beds", "other")


def paid_whole(payment: dict) -> bool:
    """True when a call without an amount paid what was left (so there is no part to take back)."""
    parts = sum(p["amount_pence"] for p in payment.get("parts", []))
    return bool(payment.get("paid")) and parts < payment["amount_pence"]


def paid_so_far(payment: dict) -> int:
    if payment.get("paid", False):
        return payment["amount_pence"]
    return sum(p["amount_pence"] for p in payment.get("parts", []))


def left_of(payment: dict) -> int:
    return payment["amount_pence"] - paid_so_far(payment)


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
        description, amount, foreign = self._what_and_how_much(body)
        paid_by = self._who_paid(by, body.get("paid_by"))
        category = self._category(body.get("category"))
        split = self._split(trip, body.get("split"))
        shared_by = self._shared_by(trip, body.get("shared_by"))
        if split is not None and shared_by is not None:
            raise bad_request("Give either a split or shared_by, not both.", "sharing_both")
        cost = Cost(ledger.next_cost_id, description, amount, paid_by.id, by.id, write_time(self.places.now),
                    *foreign, category, split, shared_by)
        ledger.next_cost_id += 1
        ledger.costs.append(cost)
        self._note(ledger, by, "added", cost.id, None, cost)
        return {"id": cost.id}

    def change_cost(self, trip: Trip, by: Member, cost_id: int, body: dict) -> dict:
        ledger, cost = self._cost_to_change(trip, by, cost_id)
        before = Cost.from_dict(cost.to_dict())
        if "category" in body:
            category = self._category(body["category"])
        if "split" in body:
            split = self._split(trip, body["split"])
        if "shared_by" in body:
            shared_by = self._shared_by(trip, body["shared_by"])
        if body.get("split") is not None and body.get("shared_by") is not None:
            raise bad_request("Give either a split or shared_by, not both.", "sharing_both")
        if any(key in body for key in ("amount",) + FOREIGN_KEYS):
            cost.fund_percent = None     # changed by hand: an ordinary cost from now on
            description, amount, foreign = self._what_and_how_much(
                {**body, "description": body.get("description", cost.description)})
            cost.description, cost.amount_pence = description, amount
            cost.foreign_amount_pence, cost.currency, cost.rate = foreign
        elif "description" in body:
            cost.description = self._what_and_how_much(
                {"description": body["description"], "amount": 1})[0]
        if "paid_by" in body:
            cost.paid_by = self._who_paid(by, body["paid_by"]).id
        if "category" in body:
            cost.category = category
        if "split" in body:
            cost.split = split
            if split is not None:
                cost.shared_by = None
        if "shared_by" in body:
            cost.shared_by = shared_by
            if shared_by is not None:
                cost.split = None
        self._note(ledger, by, "changed", cost.id, before, cost)
        return {}

    def record_shopping(self, trip: Trip, by: Member, amount: object, cost_id: int | None) -> int:
        """The shopping receipt as a cost: a new one, or the same one with its amount changed."""
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        _, pence, _ = self._what_and_how_much({"description": "Shopping", "amount": amount})
        cost = ledger.cost(cost_id) if cost_id is not None else None
        if cost is None:
            return self.add_cost(trip, by, {"description": "Shopping", "amount": amount})["id"]
        before = Cost.from_dict(cost.to_dict())
        cost.amount_pence = pence
        cost.foreign_amount_pence = cost.currency = cost.rate = None
        self._note(ledger, by, "changed", cost.id, before, cost)
        return cost.id

    def record_fuel(self, trip: Trip, by: Member, driver_id: int, pence: int, shared_by: list[int],
                    cost_id: int | None) -> int:
        """Petrol for a car as a cost: a new one, or the same one with its amount and sharers changed."""
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        cost = ledger.cost(cost_id) if cost_id is not None else None
        if cost is None:
            cost = Cost(ledger.next_cost_id, "Fuel", pence, driver_id, by.id, write_time(self.places.now),
                        None, None, None, "travel", None, list(shared_by))
            ledger.next_cost_id += 1
            ledger.costs.append(cost)
            self._note(ledger, by, "added", cost.id, None, cost)
            return cost.id
        before = Cost.from_dict(cost.to_dict())
        cost.amount_pence = pence
        cost.foreign_amount_pence = cost.currency = cost.rate = None
        cost.shared_by, cost.split = list(shared_by), None
        self._note(ledger, by, "changed", cost.id, before, cost)
        return cost.id

    def make_fund(self, trip: Trip, by: Member, body: dict) -> tuple[dict, bool]:
        """The club fund's cost: a percent of the trip's other costs. (reply, whether anything changed)"""
        if not by.organiser:
            raise organisers_only()
        if "percent" in body:
            percent = whole_or_tenth_percent(body["percent"])
            if percent is None:
                raise bad_request("The percent must be a number above 0 and up to 100, with at most one "
                                  "figure after the point.", "percent_bad")
        elif self.settings.fund_percent is not None:
            percent = whole_or_tenth_percent(self.settings.fund_percent)
        else:
            raise bad_request("Please give a percent: the club has no usual fund percent.", "percent_required")
        leave_out = body.get("leave_out", [])
        if (not isinstance(leave_out, list) or any(not isinstance(c, str) or c not in CATEGORIES for c in leave_out)):
            raise bad_request("leave_out must be a list of categories: travel, food, beds or other.", "leave_out_bad")
        held_by = body.get("held_by")
        if isinstance(held_by, bool) or not isinstance(held_by, int):
            raise bad_request("Say who holds the fund by their member number.", "held_by_bad")
        holder = self.record.member(held_by)
        if holder is None or not holder.active:
            raise bad_request("The fund must be held by a member.", "held_by_bad")
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        counted = sum(c.amount_pence for c in ledger.costs
                      if c.fund_percent is None and c.category not in leave_out)
        pence = pence_of(Fraction(counted) * percent / 100)
        if pence < 1:
            raise Refusal(409, "That comes to less than a penny, so there is nothing to put in the fund.",
                          "fund_too_small")
        shown = int(percent) if percent.denominator == 1 else float(percent)
        cost = next((c for c in ledger.costs if c.fund_percent is not None), None)
        if cost is None:
            cost = Cost(ledger.next_cost_id, "Club fund", pence, holder.id, by.id, write_time(self.places.now),
                        None, None, None, "other", None, None, shown)
            ledger.next_cost_id += 1
            ledger.costs.append(cost)
            self._note(ledger, by, "added", cost.id, None, cost)
            return {"cost_id": cost.id, "amount_pence": pence}, True
        before = Cost.from_dict(cost.to_dict())
        cost.amount_pence, cost.paid_by, cost.fund_percent = pence, holder.id, shown
        cost.foreign_amount_pence = cost.currency = cost.rate = None
        changed = (before.amount_pence, before.paid_by, before.fund_percent) != (pence, holder.id, shown)
        if changed:
            self._note(ledger, by, "changed", cost.id, before, cost)
        return {"cost_id": cost.id, "amount_pence": pence}, changed

    # ----- deposits ----------------------------------------------------------------------------------

    def record_deposit(self, trip: Trip, member_id: int, held_by: int, pence: int) -> bool:
        """Keep that the member paid `pence` to `held_by`. False when it is what was already kept."""
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        deposit = {"amount_pence": pence, "held_by": held_by}
        if ledger.deposits.get(member_id) == deposit:
            return False
        ledger.deposits[member_id] = deposit
        return True

    def take_deposit_away(self, trip: Trip, member_id: int) -> None:
        ledger = self._ledger(trip)
        if member_id not in ledger.deposits:
            raise not_found("deposit")
        self._refuse_if_settled(ledger)
        del ledger.deposits[member_id]

    def move_deposit(self, trip: Trip, target: Trip, member_id: int) -> bool:
        """A member's deposit goes along to the other trip, unless one is kept there or either is settled."""
        here = self.record.ledgers.get(trip.id)
        if here is None or member_id not in here.deposits or here.settled is not None:
            return False
        there = self._ledger(target, create=True)
        if member_id in there.deposits or there.settled is not None:
            return False
        there.deposits[member_id] = here.deposits.pop(member_id)
        return True

    def deposits_of(self, trip: Trip) -> dict[int, dict]:
        return self._ledger(trip).deposits

    def has_cost(self, trip: Trip, cost_id: int | None) -> bool:
        return cost_id is not None and self._ledger(trip).cost(cost_id) is not None

    def replace_charges(self, trip: Trip, by: Member, old_ids: list[int],
                        charges: list[tuple[str, int, int, int]]) -> list[int]:
        """Swap the costs of the last charge for new ones: (description, pence, paid_by, owed_by)."""
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        for cost_id in old_ids:
            old = ledger.cost(cost_id)
            if old is not None:
                ledger.costs.remove(old)
                self._note(ledger, by, "deleted", old.id, old, None)
        ids = []
        for description, pence, paid_by, owed_by in charges:
            cost = Cost(ledger.next_cost_id, description, pence, paid_by, by.id, write_time(self.places.now),
                        category="beds", split=[{"member_id": owed_by, "percent": 100}])
            ledger.next_cost_id += 1
            ledger.costs.append(cost)
            self._note(ledger, by, "added", cost.id, None, cost)
            ids.append(cost.id)
        return ids

    def add_lost_kit_cost(self, trip: Trip, by: Member, name: str, pence: int, paid_by: int, owed_by: int) -> int:
        """A cost of kit that will not come back, owed wholly by the one who lost it."""
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        cost = Cost(ledger.next_cost_id, f"Lost: {name}", pence, paid_by, by.id, write_time(self.places.now),
                    category="other", split=[{"member_id": owed_by, "percent": 100}])
        ledger.next_cost_id += 1
        ledger.costs.append(cost)
        self._note(ledger, by, "added", cost.id, None, cost)
        return cost.id

    def is_settled(self, trip: Trip) -> bool:
        ledger = self.record.ledgers.get(trip.id)
        return ledger is not None and ledger.settled is not None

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
        wanted = (query or {}).get("category")
        if isinstance(wanted, list):
            wanted = wanted[-1] if wanted else None
        if wanted is not None:
            if wanted not in CATEGORIES:
                raise bad_request("The category must be one of travel, food, beds or other.", "category_bad")
            shown = [cost for cost in shown if cost.category == wanted]
        totals: dict[str, int] = {}
        for cost in ledger.costs:
            key = cost.category or "uncategorised"
            totals[key] = totals.get(key, 0) + cost.amount_pence
        return {"trip_id": trip.id, "settled": ledger.settled is not None,
                "budget": budget_figures(trip, ledger),
                "total_pence": sum(cost.amount_pence for cost in shown),
                "category_totals_pence": totals,
                "costs": [self._cost_view(cost, symbol, viewer) for cost in shown]}

    def _split(self, trip: Trip, given: object) -> list | None:
        if given is None:
            return None
        message = ("A split must list each member with a whole percent from 1 to 100, adding up to 100, "
                   "with nobody twice and everybody going on the trip.")
        if not isinstance(given, list) or not given:
            raise bad_request(message, "split_bad")
        parts, seen = [], set()
        for item in given:
            if not isinstance(item, dict):
                raise bad_request(message, "split_bad")
            member_id, percent = item.get("member_id"), item.get("percent")
            if any(isinstance(v, bool) or not isinstance(v, int) for v in (member_id, percent)):
                raise bad_request(message, "split_bad")
            if not 1 <= percent <= 100 or member_id in seen or not trip.is_going(member_id):
                raise bad_request(message, "split_bad")
            seen.add(member_id)
            parts.append({"member_id": member_id, "percent": percent})
        if sum(part["percent"] for part in parts) != 100:
            raise bad_request(message, "split_bad")
        return parts

    def _shared_by(self, trip: Trip, given: object) -> list[int] | None:
        if given is None:
            return None
        message = ("shared_by must list one or more member numbers, nobody twice, "
                   "each going on the trip.")
        if not isinstance(given, list) or not given or len(set(map(repr, given))) != len(given):
            raise bad_request(message, "shared_by_bad")
        if any(isinstance(m, bool) or not isinstance(m, int) or not trip.is_going(m) for m in given):
            raise bad_request(message, "shared_by_bad")
        return list(given)

    @staticmethod
    def _heads_sharing(trip: Trip, cost: Cost) -> list[int]:
        """One entry per head: those going in sign-up order (a guest counts too), then those who left."""
        listed = set(cost.shared_by)
        heads = [b.member_id for b in trip.going if b.member_id in listed for _ in range(b.seats)]
        heads += [m for m in cost.shared_by if not trip.is_going(m)]
        return heads

    @staticmethod
    def _split_parts(cost: Cost) -> dict[int, int]:
        """What each member of a split cost owes: their percent, the leftover pennies to the first."""
        owed = [cost.amount_pence * part["percent"] // 100 for part in cost.split]
        owed[0] += cost.amount_pence - sum(owed)
        return {part["member_id"]: pence for part, pence in zip(cost.split, owed)}

    def _category(self, given: object) -> str | None:
        if given is None:
            return None
        if not isinstance(given, str) or given not in CATEGORIES:
            raise bad_request("The category must be one of travel, food, beds or other.", "category_bad")
        return given

    def change_record(self, trip: Trip) -> dict:
        return {"log": list(self._ledger(trip).log)}

    # ----- the year's accounts -----------------------------------------------------------------------

    def accounts(self, year: str, zone) -> dict:
        """Every trip of the year that has a cost, and who still has to pay or be paid on them."""
        listed = []
        for trip in self.record.trips.values():
            ledger = self.record.ledgers.get(trip.id)
            if ledger is None or not ledger.costs:
                continue
            day = trip_date_in(trip, zone)
            if day.year != int(year):
                continue
            listed.append((trip.starts_at, trip.id, day, trip, ledger))
        listed.sort(key=lambda item: item[:2])
        trips = []
        categories: dict[str, int] = {}
        to_pay: dict[int, int] = {}
        to_get: dict[int, int] = {}
        for _, _, day, trip, ledger in listed:
            totals: dict[str, int] = {}
            for cost in ledger.costs:
                key = cost.category or "uncategorised"
                totals[key] = totals.get(key, 0) + cost.amount_pence
                categories[key] = categories.get(key, 0) + cost.amount_pence
            total = sum(totals.values())
            fund = sum(cost.amount_pence for cost in ledger.costs if cost.fund_percent is not None)
            people = sum(booking.seats for booking in trip.going)
            unpaid = None
            if ledger.settled is not None:
                owed = [p for p in ledger.settled["payments"] if not p.get("paid", False)]
                unpaid = sum(left_of(p) for p in owed)
                for p in owed:
                    to_pay[p["from"]] = to_pay.get(p["from"], 0) + left_of(p)
                    to_get[p["to"]] = to_get.get(p["to"], 0) + left_of(p)
            trips.append({"id": trip.id, "title": trip.title, "date": day.isoformat(),
                          "cancelled": trip.cancelled, "total_pence": total,
                          "category_totals_pence": totals, "people": people, "fund_pence": fund,
                          "per_person_pence": pence_of(Fraction(total, people)) if people else None,
                          "settled": ledger.settled is not None, "unpaid_pence": unpaid,
                          "over_pence": (None if trip.budget_pence is None
                                         else max(0, total - allowed_pence(trip)))})
        members = [{"member_id": member_id, "name": self._name(member_id),
                    "to_pay_pence": to_pay.get(member_id, 0), "to_get_pence": to_get.get(member_id, 0)}
                   for member_id in sorted(set(to_pay) | set(to_get))]
        return {"year": int(year), "trips": trips, "total_pence": sum(t["total_pence"] for t in trips),
                "fund_pence": sum(t["fund_pence"] for t in trips),
                "category_totals_pence": categories,
                "unpaid_pence": sum(t["unpaid_pence"] or 0 for t in trips), "members": members}

    def my_accounts(self, me: Member) -> dict:
        """The caller's own payments not yet marked paid, on settled trips of every year."""
        pays, gets = [], []
        trips = sorted(self.record.trips.values(), key=lambda t: (t.starts_at, t.id))
        for trip in trips:
            ledger = self.record.ledgers.get(trip.id)
            if ledger is None or ledger.settled is None:
                continue
            for p in ledger.settled["payments"]:
                if p.get("paid", False) or me.id not in (p["from"], p["to"]):
                    continue
                entry = {"trip_id": trip.id, "title": trip.title, "amount_pence": left_of(p),
                         "pay_by": ledger.settled.get("pay_by")}
                if p["from"] == me.id:
                    pays.append({**entry, "to_name": self._seen_name(p["to"])})
                else:
                    gets.append({**entry, "from_name": self._seen_name(p["from"])})
        return {"pays": pays, "gets": gets}

    # ----- who owes whom -----------------------------------------------------------------------------

    def settlement(self, trip: Trip, viewer: Member) -> dict:
        self._may_see(trip, viewer, own_deposit_counts=True)
        ledger = self._ledger(trip)
        figures = ledger.settled if ledger.settled is not None else self._work_out(trip, ledger)
        shares = [{"late_dropout": False, **s, "name": self._name(s["member_id"])} for s in figures["shares"]]
        payments = [{**p, "paid": p.get("paid", False), "from_name": self._name(p["from"]),
                     "to_name": self._name(p["to"]), "paid_so_far_pence": paid_so_far(p),
                     "left_pence": left_of(p), "parts": [dict(part) for part in p.get("parts", [])]}
                    for p in figures["payments"]]
        if not viewer.organiser:
            shares = [share for share in shares if share["member_id"] == viewer.id]
            payments = [p for p in payments if viewer.id in (p["from"], p["to"])]
        if not viewer.organiser:
            payments = [{**p, "from_name": self._seen_name(p["from"]), "to_name": self._seen_name(p["to"])}
                        for p in payments]
        return {"trip_id": trip.id, "settled": ledger.settled is not None,
                "total_pence": figures["total_pence"], "shares": shares, "payments": payments,
                "pay_by": figures.get("pay_by")}

    def mark_paid(self, trip: Trip, by: Member, body: dict) -> None:
        """The caller's payment to `to` is made; an organiser may name whose with `from`."""
        self._may_see(trip, by)
        undo = body.get("undo", False)
        if not isinstance(undo, bool):
            raise bad_request("undo must be true or false.", "undo_bad")
        amount = None
        if "amount" in body:
            if undo:
                raise bad_request("Taking back a part takes no amount.", "amount_bad")
            try:
                amount = parse_amount(body["amount"])
            except BadAmount as problem:
                raise bad_request(str(problem), "amount_bad")
            if amount < 1:
                raise bad_request("The amount must be more than nothing.", "amount_bad")
        ledger = self._ledger(trip)
        if ledger.settled is None:
            raise Refusal(409, "The costs of this trip are not settled yet, so nothing can be marked paid.",
                          "not_settled")
        payer = by.id
        if body.get("from") is not None and body["from"] != by.id:
            if not by.organiser:
                raise organisers_only()
            payer = body["from"]
        target = body.get("to")
        if isinstance(payer, bool) or isinstance(target, bool):
            raise not_found("payment")
        for payment in ledger.settled["payments"]:
            if payment["from"] == payer and payment["to"] == target:
                break
        else:
            raise not_found("payment")
        if undo:
            if not payment.get("parts") or (payment.get("paid") and paid_whole(payment)):
                raise Refusal(409, "There is no part of that payment to take back.", "no_part")
            payment["parts"].pop()
            payment["paid"] = False
            return
        if amount is None:
            payment["paid"] = True
            return
        if payment.get("paid", False):
            raise Refusal(409, "That payment is already paid.", "already_paid")
        left = left_of(payment)
        if amount > left:
            raise bad_request("That is more than is left to pay, "
                              f"{show_amount(left, self._symbol())}.", "amount_bad")
        payment.setdefault("parts", []).append({"amount_pence": amount, "at": write_time(self.places.now)})
        if amount == left:
            payment["paid"] = True
        self.places.notices.append(Notice(tell.PART_PAID, payment["to"], trip.id, {
            "payer": self._name(payment["from"]), "paid": show_amount(amount, self._symbol()),
            "still": show_amount(left - amount, self._symbol())}))

    def settle(self, trip: Trip, pay_by: str | None = None) -> bool:
        """Freeze the figures and tell each person who owes. False when it was already settled."""
        ledger = self._ledger(trip, create=True)
        if ledger.settled is not None:
            return False
        if not trip.has_started(self.places.now):
            raise Refusal(409, "This trip has not started yet, so its accounts cannot be settled.",
                          "trip_not_started")
        figures = self._work_out(trip, ledger)
        figures["payments"] = [{**payment, "paid": False} for payment in figures["payments"]]
        figures["pay_by"] = pay_by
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

    def late_dropouts(self, trip: Trip, ledger: Ledger) -> set[int]:
        """Those who left in the late window, are not going now, and still share the costs."""
        if not self._late_drop_outs_pay():
            return set()
        return {drop["member_id"] for drop in ledger.late_drops if not trip.is_going(drop["member_id"])}

    def _divide(self, amount: int, sharing: list[int]) -> list[tuple[int, int]]:
        parts = self.rules.split(amount, list(sharing))
        if (not isinstance(parts, list) or len(parts) != len(sharing) or sum(parts) != amount
                or any(isinstance(part, bool) or not isinstance(part, int) for part in parts)):
            raise RuntimeError("the cost splitter did not divide the cost exactly")
        return list(zip(sharing, parts))

    def _late_part_only(self, amount: int, sharing: list[int], today: list[tuple[int, int]],
                        late: set[int], percent: int) -> list[tuple[int, int]]:
        """Late drop-outs owe `percent` of what they would owe today; the rest is shared by those who went."""
        going = [person for person in sharing if person not in late]
        if not going:
            return today
        would_owe: dict[int, int] = {}
        for person, part in today:
            if person in late:
                would_owe[person] = would_owe.get(person, 0) + part
        owe = {person: pence_of(Fraction(part * percent, 100)) for person, part in would_owe.items()}
        rest = self._divide(amount - sum(owe.values()), going)
        return list(owe.items()) + rest

    def _work_out(self, trip: Trip, ledger: Ledger) -> dict:
        people = self.people_sharing(trip, ledger)
        late = self.late_dropouts(trip, ledger)
        percent = self.settings.late_dropout_percent
        owes: dict[int, int] = {}
        paid: dict[int, int] = {}
        for cost in ledger.costs:
            paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
            if cost.split:
                for person, part in self._split_parts(cost).items():
                    owes[person] = owes.get(person, 0) + part
                continue
            sharing = self._heads_sharing(trip, cost) if cost.shared_by else people
            if not sharing:
                continue
            parts = self._divide(cost.amount_pence, sharing)
            if not cost.shared_by and late and percent < 100:
                parts = self._late_part_only(cost.amount_pence, sharing, parts, late, percent)
            for person, part in parts:
                if part or not (person in late and percent == 0):
                    owes[person] = owes.get(person, 0) + part
        for member_id, deposit in ledger.deposits.items():
            if deposit["held_by"] != member_id:   # money passed on to the holder
                paid[member_id] = paid.get(member_id, 0) + deposit["amount_pence"]
                paid[deposit["held_by"]] = paid.get(deposit["held_by"], 0) - deposit["amount_pence"]
        shares = [{"member_id": member_id, "name": self._name(member_id),
                   "owes_pence": owes.get(member_id, 0), "paid_pence": paid.get(member_id, 0),
                   "balance_pence": paid.get(member_id, 0) - owes.get(member_id, 0),
                   "late_dropout": member_id in late}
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

    def _may_see(self, trip: Trip, viewer: Member, own_deposit_counts: bool = False) -> None:
        """Organisers, people going, and a late drop-out the club still charges (they share the costs)."""
        if viewer.organiser or trip.is_going(viewer.id):
            return
        if self._late_drop_outs_pay() and any(
                d["member_id"] == viewer.id for d in self._ledger(trip).late_drops):
            return
        if any(viewer.id in (cost.shared_by or ()) for cost in self._ledger(trip).costs):
            return
        if own_deposit_counts and viewer.id in self._ledger(trip).deposits:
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

    def _what_and_how_much(self, body: dict) -> tuple[str, int, tuple]:
        description = body.get("description")
        if not isinstance(description, str) or not description.strip():
            raise bad_request("Please say what the cost was for.", "description_required")
        given = [key for key in FOREIGN_KEYS if body.get(key) is not None]
        if "rate" not in given and "foreign_amount" in given and "currency" in given:
            body = {**body, "rate": self._club_rate(body["currency"])}
            given.append("rate")
        if given and body.get("amount") is not None:
            raise bad_request("Give either an amount or a foreign amount with its currency and rate, "
                              "not both.", "amount_bad")
        if given and len(given) < len(FOREIGN_KEYS):
            raise bad_request("A foreign amount needs its currency and its rate too.", "foreign_incomplete")
        if given:
            return description.strip(), *self._foreign(body)
        if body.get("amount") is None:
            raise bad_request("Please give the amount of the cost.", "amount_required")
        try:
            amount = parse_amount(body["amount"])
        except BadAmount as problem:
            raise bad_request(str(problem), "amount_bad")
        if amount < 1:
            raise bad_request("The amount must be more than nothing.", "amount_bad")
        return description.strip(), amount, (None, None, None)

    def _club_rate(self, currency: object) -> str:
        if isinstance(currency, str):
            rate = self.settings.exchange_rates.get(currency.strip().upper())
            if rate is not None:
                return rate
        raise bad_request("The club has no rate for that currency; please give the rate.", "rate_unknown")

    def _foreign(self, body: dict) -> tuple[int, tuple]:
        currency = body["currency"]
        if not isinstance(currency, str) or not re.fullmatch(r"[A-Za-z]{3}", currency.strip()):
            raise bad_request("The currency must be three letters such as KGS.", "currency_bad")
        try:
            minor = parse_amount(body["foreign_amount"])
            rate, rate_text = parse_rate(body["rate"])
        except BadAmount as problem:
            raise bad_request(str(problem), "amount_bad")
        amount = pence_of(minor * rate)
        if minor < 1 or amount < 1:
            raise bad_request("The amount must be more than nothing.", "amount_bad")
        return amount, (minor, currency.strip().upper(), rate_text)

    # ----- small things ------------------------------------------------------------------------------

    def _ledger(self, trip: Trip, create: bool = False) -> Ledger:
        if create:
            return self.record.ledgers.setdefault(trip.id, Ledger())
        return self.record.ledgers.get(trip.id) or Ledger()

    def _note(self, ledger: Ledger, by: Member, action: str, cost_id: int, before: Cost | None,
              after: Cost | None) -> None:
        """nothing is overwritten without a trace; a deleted cost leaves the list but not the record."""
        ledger.log.append({"at": write_time(self.places.now), "by": "former member" if by.forgotten else by.email, "action": action,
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
            "foreign_amount": cost.to_dict()["foreign_amount"], "currency": cost.currency, "rate": cost.rate,
            "category": cost.category, "split": cost.to_dict()["split"],
            "shared_by": cost.to_dict()["shared_by"]}


def allowed_pence(trip: Trip) -> int:
    """What the budget allows for everybody going, guests included."""
    return (trip.budget_pence or 0) * sum(booking.seats for booking in trip.going)


def budget_figures(trip: Trip, ledger) -> dict | None:
    if trip.budget_pence is None:
        return None
    allowed = allowed_pence(trip)
    return {"per_person_pence": trip.budget_pence, "people": sum(b.seats for b in trip.going),
            "allowed_pence": allowed, "left_pence": allowed - sum(cost.amount_pence for cost in ledger.costs)}
