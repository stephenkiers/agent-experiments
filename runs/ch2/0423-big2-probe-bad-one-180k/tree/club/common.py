"""Shared odds and ends: amounts, shares, accounts, and the text and delivery of mail.

Money is whole pence as integers everywhere inside the club, pounds and pence only at the edge.

- A cost is divided among the people who went: every booking going counts one person for the member
  and one for their guest, and the member pays the guest's share. Someone who dropped out in the late
  window still shares costs, unless the club's settings say otherwise.
- Organisers record costs for anyone; a member who is going records their own. A member sees the
  costs and their own balance, nobody else's. Every change is kept in a record.
- How a cost is divided (`split`) and how balances become payments (`plan`) can be swapped by naming a
  Python module in the environment (`COST_SPLITTER`, `SETTLEMENT_PLANNER`), in the way `MAIL_SENDER`
  swaps the post. A module that cannot be loaded stops the server from starting, with one plain line.
- Each mail is one JSON file in `DATA_DIR/outbox/`; with `MAIL_SENDER` set, that module's
  `send(message)` gets every mail instead. A mail that cannot be sent never fails the action: it is
  kept in the club's list of failed mail.
"""

from __future__ import annotations

import copy
import importlib
import itertools
import json
import os
import re
import threading
import time
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from datetime import datetime
from pathlib import Path
from string import Template
from typing import Callable

from . import audit, budget, parts
from .audit import Entry
from .cabin_words import CABIN_WORDING
from .clock import time_for_member, trip_time_text, write_time
from .deposits import involved as deposit_involved, moves as deposit_moves
from .ledger import CATEGORIES, Cost, Ledger
from .limits import trim_key, within_quota
from .meal_words import BUILT_IN as MEAL_WORDING
from .records import ClubRecord, Member, Trip
from .refusals import Refusal, bad_request, not_found
from .settings import DAY_WORDS, ROW_SHAPES, ClubSettings, ServerSettings, StartupProblem

CLUB = "club"
NO_REPLY = "no-reply@club.example"


# ----- text ---------------------------------------------------------------------------------------

_TYPED = re.compile(r"(?:[£€$]\s*)?(\d+)(?:[.,](\d{1,2}))?")


SENT_ON = "Sent to you because the trip's only contact did this."


class BadAmount(ValueError):
    """The text is not an amount; the message says what is wanted, in plain words."""


def clean_text(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise BadAmount("Please give the amount as pounds and pence, such as 12.50.")
    text = str(value).strip()
    found = _TYPED.fullmatch(text)
    if not found:
        raise BadAmount("The amount must be pounds and pence such as 12.50, with at most two figures "
                        "after the point.")
    pounds, pence = found.group(1), (found.group(2) or "").ljust(2, "0")
    return int(pounds) * 100 + int(pence or 0)


def read_amount(pence: int, symbol: str) -> str:
    sign = "-" if pence < 0 else ""
    return f"{sign}{symbol}{abs(pence) // 100}.{abs(pence) % 100:02d}"


def round_pence(value) -> int:
    """A sum of money worked out from another one, as whole pence: to the nearest penny, an exact half
    penny going down. Give it an int, a Fraction or a Decimal, never a float, so that nothing is lost
    before the rounding. Every conversion, percentage and price times a number is rounded here."""
    exact = Fraction(value)
    whole = exact.numerator // exact.denominator
    return whole + 1 if exact - whole > Fraction(1, 2) else whole


def show_pence_text(pence: int) -> str:
    """Whole pence as text with two figures after the point: 1500 -> '15.00'."""
    return f"{pence // 100}.{pence % 100:02d}"


def read_rate(value: object) -> tuple[str, Fraction]:
    """A rate given as a number or as text: (the text to keep, the exact value). Raises BadAmount."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise BadAmount("The rate must be a number above 0, such as 0.0091.")
    text = str(value).strip()
    try:
        exact = Fraction(Decimal(text))
    except (InvalidOperation, ValueError):
        raise BadAmount("The rate must be a number above 0, such as 0.0091.")
    if not exact.denominator or exact <= 0 or not Decimal(text).is_finite():
        raise BadAmount("The rate must be a number above 0, such as 0.0091.")
    return text, exact


def read_currency(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z]{3}", value.strip()):
        raise BadAmount("The currency must be three letters, such as KGS.")
    return value.strip().upper()


# ----- lists --------------------------------------------------------------------------------------

def sort_people(amount_pence: int, people: list[int]) -> list[int]:
    base, odd = divmod(amount_pence, len(people))
    shares = [base] * len(people)
    for turn in range(odd):
        shares[turn] += 1
    return shares


def balance_sheet(balances: list[dict]) -> list[dict]:
    """`balances` is [{"member_id", "balance_pence"}], positive meaning the person is owed. Returns
    [{"from", "to", "amount_pence"}]. The people are split into as many groups as possible whose
    balances cancel out on their own (found exactly for up to EXACT_UP_TO people with a balance);
    a group of n people needs n - 1 payments. Inside a group the biggest debt pays the biggest credit
    first. Ties are broken by member id. Past EXACT_UP_TO people one group is settled.
    """
    owed = {b["member_id"]: b["balance_pence"] for b in balances if b["balance_pence"] > 0}
    owing = {b["member_id"]: -b["balance_pence"] for b in balances if b["balance_pence"] < 0}
    payments: list[dict] = []

    def pay(debtor: int, creditor: int, amount: int) -> None:
        payments.append({"from": debtor, "to": creditor, "amount_pence": amount})
        owing[debtor] -= amount
        owed[creditor] -= amount
        for table, person in ((owing, debtor), (owed, creditor)):
            if table[person] == 0:
                del table[person]

    people = sorted(set(owing) | set(owed))
    signed = {**{m: -v for m, v in owing.items()}, **owed}
    for group in _columns(people, signed):
        _fill_column(group, owing, owed, pay)
    return payments


def _fill_column(group: list[int], owing: dict, owed: dict, pay: Callable) -> None:
    debtors = {m: owing[m] for m in group if m in owing}
    creditors = {m: owed[m] for m in group if m in owed}
    while debtors and creditors:
        debtor = max(sorted(debtors), key=lambda person: debtors[person])
        creditor = max(sorted(creditors), key=lambda person: creditors[person])
        amount = min(debtors[debtor], creditors[creditor])
        pay(debtor, creditor, amount)
        debtors[debtor] -= amount
        creditors[creditor] -= amount
        for table, person in ((debtors, debtor), (creditors, creditor)):
            if table[person] == 0:
                del table[person]


EXACT_UP_TO = 16


def _columns(people: list[int], signed: dict[int, int]) -> list[list[int]]:
    count = len(people)
    if count == 0:
        return []
    if count > EXACT_UP_TO:
        return [people]
    total = [0] * (1 << count)
    for mask in range(1, 1 << count):
        low = (mask & -mask).bit_length() - 1
        total[mask] = total[mask & (mask - 1)] + signed[people[low]]
    best = [0] * (1 << count)
    last = [0] * (1 << count)
    for mask in range(1, 1 << count):
        top, pick = -1, 0
        for i in range(count):
            if mask >> i & 1 and best[mask ^ (1 << i)] > top:
                top, pick = best[mask ^ (1 << i)], i
        best[mask] = top + (1 if total[mask] == 0 else 0)
        last[mask] = pick
    order: list[int] = []
    mask = (1 << count) - 1
    while mask:
        order.append(last[mask])
        mask ^= 1 << last[mask]
    order.reverse()
    groups: list[list[int]] = [[]]
    running = 0
    for i in order:
        groups[-1].append(people[i])
        running += signed[people[i]]
        if running == 0:
            groups.append([])
    return [sorted(g) for g in groups if g]


@dataclass
class Rules:
    split: Callable[[int, list[int]], list[int]] = sort_people
    plan: Callable[[list[dict]], list[dict]] = balance_sheet


def load_rules(server: ServerSettings) -> Rules:
    rules = Rules()
    if server.cost_splitter:
        rules.split = _function_of(server.cost_splitter, "split", "cost splitter")
    if server.settlement_planner:
        rules.plan = _function_of(server.settlement_planner, "plan", "settlement planner")
    return rules


def _function_of(module_name: str, function: str, what: str) -> Callable:
    try:
        module = importlib.import_module(module_name)
    except Exception:
        raise StartupProblem(f"The {what} module {module_name} could not be loaded.")
    if not callable(getattr(module, function, None)):
        raise StartupProblem(f"The {what} module {module_name} has no {function} function.")
    return getattr(module, function)


def _checked(rules: Rules, amount_pence: int, people: list[int]) -> list[int]:
    parts = rules.split(amount_pence, list(people))
    if (not isinstance(parts, list) or len(parts) != len(people) or sum(parts) != amount_pence
            or any(isinstance(part, bool) or not isinstance(part, int) for part in parts)):
        raise RuntimeError("the cost splitter did not divide the cost exactly")
    return parts


_BOTH_SHARES = "A cost can be split by percent or shared by some members, not both."


def split_parts(cost: Cost) -> dict[int, int]:
    """What each member owes of a cost shared by percentages: the percent of it, in whole pence, rounded
    down, with any penny left over going to the first member listed."""
    parts = {part["member_id"]: cost.amount_pence * part["percent"] // 100 for part in cost.split}
    parts[cost.split[0]["member_id"]] += cost.amount_pence - sum(parts.values())
    return parts


# ----- slots --------------------------------------------------------------------------------------

class Timetable:
    """The rules for one moment (`book` carries the time and the rows to add)."""

    def __init__(self, record: ClubRecord, rules: Rules, book):
        self.record = record
        self.rules = rules
        self.book = book
        self.settings = book.settings

    def mark_paid(self, trip: Trip, member_id: int, heads: int, ahead: list[int]) -> None:
        """`ahead` is who was going before them in sign-up order, so they keep their place."""
        drops = self._sheet(trip, create=True).late_drops
        drops[:] = [drop for drop in drops if drop["member_id"] != member_id]
        drops.append({"member_id": member_id, "heads": heads, "ahead": list(ahead)})

    def add_slot(self, trip: Trip, by: Member, body: dict) -> dict:
        if not by.organiser and by.id not in {item.member_id for item in trip.going}:
            raise Refusal(403, "Only people going on this trip can record its costs.", "not_on_trip")
        sheet = self._sheet(trip, create=True)
        self._refuse_if_closed(sheet)
        description = body.get("description")
        if not isinstance(description, str) or not description.strip():
            raise bad_request("Please say what the cost was for.", "description_required")
        money = self._money(body, required=True)
        category = self._category(body)
        split = self._split(trip, body)
        shared_by = self._shared_by(trip, body)
        if split and shared_by:
            raise bad_request(_BOTH_SHARES, "split_and_shared_by")
        paid_by = self._who_paid(by, body.get("paid_by"))
        cost = Cost(sheet.next_cost_id, description.strip(), money["amount_pence"], paid_by.id, by.id,
                    write_time(self.book.now), category=category, split=split, shared_by=shared_by)
        cost.set_money(money)
        sheet.next_cost_id += 1
        sheet.costs.append(cost)
        self._note(sheet, by, "added", cost.id, None, cost)
        return {"id": cost.id}

    def shopping_slot(self, trip: Trip, by: Member, cost_id: int | None, body: dict) -> int:
        """The receipt of the shopping: the one cost called Shopping. Marking the shopping done again changes the
        amount of that same cost, whoever recorded it; if it has been deleted a new one is made."""
        sheet = self._sheet(trip, create=True)
        self._refuse_if_closed(sheet)
        money = self._money(body, required=True)
        cost = sheet.cost(cost_id) if cost_id is not None else None
        if cost is None:
            asked = {key: body[key] for key in ("amount", "foreign_amount", "currency", "rate") if key in body}
            return self.add_slot(trip, by, {"description": "Shopping", **asked})["id"]
        before = copy.copy(cost)
        cost.set_money(money)
        self._note(sheet, by, "changed", cost.id, before, cost)
        return cost.id

    def fuel_slot(self, trip: Trip, by: Member, cost_id: int | None, money: dict, driver_id: int,
                  rider_ids: list[int]) -> tuple[int, bool]:
        """The petrol for one car: the one cost called Fuel, paid by the driver and shared by the people in
        the car. Doing it again changes that same cost; if it has been deleted a new one is made."""
        sheet = self._sheet(trip, create=True)
        self._refuse_if_closed(sheet)
        sharing = [driver_id, *rider_ids]
        cost = sheet.cost(cost_id) if cost_id is not None else None
        if cost is None:
            cost = Cost(sheet.next_cost_id, "Fuel", money["amount_pence"], driver_id, by.id,
                        write_time(self.book.now), category="travel", shared_by=sharing)
            cost.set_money(money)
            sheet.next_cost_id += 1
            sheet.costs.append(cost)
            self._note(sheet, by, "added", cost.id, None, cost)
            return cost.id, True
        before = copy.copy(cost)
        cost.set_money(money)
        cost.shared_by, cost.split = sharing, None
        changed = before != cost
        if changed:
            self._note(sheet, by, "changed", cost.id, before, cost)
        return cost.id, changed

    def lost_slot(self, trip: Trip, by: Member, item: str, pence: int, payer_id: int, loser_id: int) -> int:
        """A cost of its own for kit that will not come back, paid by `payer_id` and owed wholly by the loser."""
        sheet = self._sheet(trip, create=True)
        self._refuse_if_closed(sheet)
        cost = Cost(sheet.next_cost_id, f"Lost: {item}", pence, payer_id, by.id, write_time(self.book.now),
                    category="other", split=[{"member_id": loser_id, "percent": 100}])
        sheet.next_cost_id += 1
        sheet.costs.append(cost)
        self._note(sheet, by, "added", cost.id, None, cost)
        return cost.id

    def charge_beds(self, trip: Trip, by: Member, payer: int, old_ids: list[int],
                    charges: list[tuple[int, str, int]]) -> list[int]:
        """Replace the bed costs of the last charge with one cost per person, each shared 100 percent by them."""
        sheet = self._sheet(trip, create=True)
        self._refuse_if_closed(sheet)
        for cost_id in old_ids:
            old = sheet.cost(cost_id)
            if old is not None:
                sheet.costs.remove(old)
                self._note(sheet, by, "deleted", old.id, old, None)
        made = []
        for member_id, room, pence in charges:
            cost = Cost(sheet.next_cost_id, f"Bed in {room}", pence, payer, by.id, write_time(self.book.now),
                        split=[{"member_id": member_id, "percent": 100}])
            sheet.next_cost_id += 1
            sheet.costs.append(cost)
            self._note(sheet, by, "added", cost.id, None, cost)
            made.append(cost.id)
        return made

    def move_slot(self, trip: Trip, by: Member, cost_id: int, body: dict) -> dict:
        sheet, cost = self._slot(trip, by, cost_id)
        before = copy.copy(cost)
        if "category" in body:
            cost.category = self._category(body)
        if "split" in body or "shared_by" in body:
            split, shared_by = self._split(trip, body), self._shared_by(trip, body)
            if split and shared_by:
                raise bad_request(_BOTH_SHARES, "split_and_shared_by")
            cost.split, cost.shared_by = split, shared_by
        if "description" in body:
            words = body["description"]
            if not isinstance(words, str) or not words.strip():
                raise bad_request("Please say what the cost was for.", "description_required")
            cost.description = words.strip()
        money = self._money(body, required=False)
        if money is not None:
            if money["amount_pence"] != cost.amount_pence:
                cost.fund_percent = None
            cost.set_money(money)
        if "paid_by" in body:
            cost.paid_by = self._who_paid(by, body["paid_by"]).id
        self._note(sheet, by, "changed", cost.id, before, cost)
        return {}

    @staticmethod
    def _split(trip: Trip, body: dict) -> list | None:
        value = body.get("split")
        if value is None:
            return None
        message = ("The split must list each member going on the trip once, with a whole percent from 1 to 100, "
                   "adding up to 100.")
        if not isinstance(value, list) or not value:
            raise bad_request(message, "split_bad")
        going = {item.member_id for item in trip.going}
        seen, total, kept = set(), 0, []
        for part in value:
            if not isinstance(part, dict):
                raise bad_request(message, "split_bad")
            who, percent = part.get("member_id"), part.get("percent")
            if (isinstance(who, bool) or not isinstance(who, int) or isinstance(percent, bool)
                    or not isinstance(percent, int) or not 1 <= percent <= 100 or who in seen or who not in going):
                raise bad_request(message, "split_bad")
            seen.add(who)
            total += percent
            kept.append({"member_id": who, "percent": percent})
        if total != 100:
            raise bad_request(message, "split_bad")
        return kept

    @staticmethod
    def _shared_by(trip: Trip, body: dict) -> list | None:
        value = body.get("shared_by")
        if value is None:
            return None
        message = "The members sharing a cost must be a list of one or more members going on the trip, none listed twice."
        if not isinstance(value, list) or not value:
            raise bad_request(message, "shared_by_bad")
        going = {item.member_id for item in trip.going}
        for member_id in value:
            if isinstance(member_id, bool) or not isinstance(member_id, int) or member_id not in going:
                raise bad_request(message, "shared_by_bad")
        if len(set(value)) != len(value):
            raise bad_request(message, "shared_by_bad")
        return list(value)

    def shared_owes(self, trip: Trip, cost: Cost) -> dict[int, int]:
        """What each member owes of a cost shared equally by head by `shared_by`: those going in sign-up
        order, a guest being a second head, then anyone listed who no longer goes, one head each."""
        heads: list[int] = []
        for booking in trip.going:
            if booking.member_id in cost.shared_by:
                heads.extend([booking.member_id] * booking.weight)
        going = {booking.member_id for booking in trip.going}
        heads.extend(member_id for member_id in cost.shared_by if member_id not in going)
        owes: dict[int, int] = {}
        for member_id, part in zip(heads, _checked(self.rules, cost.amount_pence, heads)):
            owes[member_id] = owes.get(member_id, 0) + part
        return owes

    def fund_slot(self, trip: Trip, by: Member, percent, held_by: int, leave_out: list) -> tuple[dict, bool]:
        """The club fund: the one cost called Club fund, a percent of the other costs. Doing it again changes
        that same cost; if it has been deleted, or was changed by hand, a new one is made."""
        sheet = self._sheet(trip, create=True)
        self._refuse_if_closed(sheet)
        base = sum(cost.amount_pence for cost in sheet.costs
                   if cost.fund_percent is None and (cost.category is None or cost.category not in leave_out))
        pence = round_pence(Fraction(base) * Fraction(Decimal(str(percent))) / 100)
        if pence < 1:
            raise Refusal(409, "That comes to less than a penny, so there is nothing for the fund.", "fund_too_small")
        cost = next((one for one in sheet.costs if one.fund_percent is not None), None)
        if cost is None:
            cost = Cost(sheet.next_cost_id, "Club fund", pence, held_by, by.id, write_time(self.book.now),
                        category="other", fund_percent=percent)
            sheet.next_cost_id += 1
            sheet.costs.append(cost)
            self._note(sheet, by, "added", cost.id, None, cost)
            return {"cost_id": cost.id, "amount_pence": pence}, True
        before = copy.copy(cost)
        cost.amount_pence, cost.foreign_amount, cost.currency, cost.rate = pence, None, None, None
        cost.paid_by, cost.fund_percent = held_by, percent
        changed = before != cost
        if changed:
            self._note(sheet, by, "changed", cost.id, before, cost)
        return {"cost_id": cost.id, "amount_pence": pence}, changed

    @staticmethod
    def _category(body: dict) -> str | None:
        value = body.get("category")
        if value is not None and value not in CATEGORIES:
            raise bad_request("The category must be one of: " + ", ".join(CATEGORIES) + ", or null.",
                              "category_bad")
        return value

    def _club_rate(self, currency: object) -> str:
        try:
            code = read_currency(currency)
        except BadAmount as problem:
            raise bad_request(str(problem), "foreign_bad")
        rate = self.settings.exchange_rates.get(code)
        if rate is None:
            raise bad_request(f"The club has no rate for {code}, so please give the rate.", "rate_unknown")
        return rate

    def _money(self, body: dict, required: bool) -> dict | None:
        """What a request says about the amount of a cost: `amount`, or `foreign_amount` with `currency`
        and `rate`. None when it says nothing and that is allowed."""
        foreign = [key for key in ("foreign_amount", "currency", "rate") if key in body]
        if "rate" not in body and "foreign_amount" in body and "currency" in body and "amount" not in body:
            body = {**body, "rate": self._club_rate(body["currency"])}
            foreign.append("rate")
        if foreign and "amount" in body:
            raise bad_request("Give either the amount or a foreign amount with its currency and rate, "
                              "not both.", "amount_twice")
        if foreign:
            if len(foreign) < 3:
                raise bad_request("A foreign amount needs the foreign amount, the currency and the rate "
                                  "together.", "foreign_incomplete")
            try:
                cents = clean_text(body["foreign_amount"])
                currency = read_currency(body["currency"])
                text, rate = read_rate(body["rate"])
            except BadAmount as problem:
                raise bad_request(str(problem), "foreign_bad")
            pence = round_pence(cents * rate)
            if pence < 1:
                raise bad_request("The amount must be more than nothing.", "amount_bad")
            return {"amount_pence": pence, "foreign_amount": show_pence_text(cents), "currency": currency,
                    "rate": text}
        if "amount" not in body:
            if required:
                raise bad_request("Please give the amount of the cost.", "amount_required")
            return None
        if body["amount"] is None:
            raise bad_request("Please give the amount of the cost.", "amount_required")
        try:
            amount = clean_text(body["amount"])
        except BadAmount as problem:
            raise bad_request(str(problem), "amount_bad")
        if amount < 1:
            raise bad_request("The amount must be more than nothing.", "amount_bad")
        return {"amount_pence": amount, "foreign_amount": None, "currency": None, "rate": None}

    def drop_slot(self, trip: Trip, by: Member, cost_id: int) -> dict:
        sheet, cost = self._slot(trip, by, cost_id)
        sheet.costs.remove(cost)
        self._note(sheet, by, "deleted", cost.id, cost, None)
        return {}

    def slots(self, trip: Trip, viewer: Member, category: str | None = None) -> dict:
        self._may_see(trip, viewer)
        if category is not None and category not in CATEGORIES:
            raise bad_request("The category must be one of: " + ", ".join(CATEGORIES) + ".", "category_bad")
        sheet = self._sheet(trip)
        symbol = self.settings.currency_symbol
        lines, running, by_category = [], 0, {}
        for cost in sheet.costs:
            key = cost.category or "uncategorised"
            by_category[key] = by_category.get(key, 0) + cost.amount_pence
            if category is not None and cost.category != category:
                continue
            running += cost.amount_pence
            payer = self.record.member(cost.paid_by)
            if payer is None:
                name = "Former member"
            else:
                name = payer.shown_to(viewer)
            lines.append({"id": cost.id, "description": cost.description, "amount_pence": cost.amount_pence,
                          "paid_by": cost.paid_by, "entered_by": cost.entered_by, "at": cost.at,
                          "amount": ROW_SHAPES["sum"] % (symbol, *divmod(cost.amount_pence, 100)),
                          "foreign_amount": cost.foreign_amount, "currency": cost.currency, "rate": cost.rate,
                          "category": cost.category, "split": [dict(part) for part in cost.split] if cost.split else None,
                          "shared_by": list(cost.shared_by) if cost.shared_by else None,
                          "fund_percent": cost.fund_percent,
                          "paid_by_name": name})
        return {"trip_id": trip.id, "settled": sheet.settled is not None, "total_pence": running, "costs": lines,
                "category_totals_pence": by_category, "budget": budget.figures(trip, sheet)}

    def history(self, trip: Trip) -> dict:
        return {"log": list(self._sheet(trip).log)}

    # ----- overview ------------------------------------------------------------------------------

    def overview(self, trip: Trip, viewer: Member) -> dict:
        if not viewer.organiser and viewer.id not in [item.member_id for item in trip.going]:
            late = [drop["member_id"] for drop in self._sheet(trip).late_drops]
            if (not self.settings.late_dropout_pays or viewer.id not in late) and not self._shares_a_cost(trip, viewer) \
                    and not deposit_involved(trip, viewer.id):
                raise Refusal(403, "Only people who went on this trip can see its costs.", "not_on_trip")
        sheet = self._sheet(trip)
        figures = sheet.settled if sheet.settled is not None else self._draft(trip, sheet)
        figures = {**figures, "shares": [{**share, "late_dropout": share.get(
            "late_dropout", self._is_late(trip, sheet, share["member_id"]))} for share in figures["shares"]]}
        reply = {"trip_id": trip.id, "settled": sheet.settled is not None, "total_pence": figures["total_pence"],
                 "pay_by": figures.get("pay_by")}
        payments = [parts.shown(line) for line in figures["payments"]]
        if viewer.organiser:
            reply["shares"], reply["payments"] = figures["shares"], payments
            return reply
        if sheet.settled is None and self.rules.split is sort_people:
            reply["shares"] = self._own_line(trip, sheet, viewer)
        else:
            reply["shares"] = [share for share in figures["shares"] if share["member_id"] == viewer.id]
        reply["payments"] = []
        for line in payments:
            if viewer.id != line["from"] and viewer.id != line["to"]:
                continue
            line = dict(line)
            for end in ("from", "to"):
                person = self.record.members.get(line[end])
                shown = "Former member"
                if person is not None:
                    shown = person.shown_to(viewer)
                line[end + "_name"] = shown
            reply["payments"].append(line)
        return reply

    def _own_line(self, trip: Trip, sheet: Ledger, viewer: Member) -> list[dict]:
        queue = self.cost_lines(trip, sheet)
        spots = [spot for spot, member_id in enumerate(queue) if member_id == viewer.id]
        owes = paid = 0
        for cost in sheet.costs:
            if cost.paid_by == viewer.id:
                paid += cost.amount_pence
            if cost.split:
                owes += split_parts(cost).get(viewer.id, 0)
                continue
            if cost.shared_by:
                owes += self.shared_owes(trip, cost).get(viewer.id, 0)
                continue
            usual = self._late_parts(trip, sheet, cost.amount_pence)
            if usual is not None:
                owes += usual.get(viewer.id, 0)
                continue
            for spot in spots:
                owes += (cost.amount_pence + len(queue) - 1 - spot) // len(queue)
        late = self._is_late(trip, sheet, viewer.id)
        if late and self.settings.late_dropout_percent == 0 and self._late_parts(trip, sheet, 1) is not None:
            spots = spots if owes else []  # owing nothing, they are only here for something else
        moved = deposit_moves(trip).get(viewer.id)
        paid += moved or 0
        if (not sheet.costs and not moved) or not (moved or spots or any(cost.paid_by == viewer.id or (
                cost.split and viewer.id in split_parts(cost)) or (
                cost.shared_by and viewer.id in cost.shared_by) for cost in sheet.costs)):
            return []
        return [{"member_id": viewer.id, "name": viewer.name, "owes_pence": owes, "paid_pence": paid,
                 "balance_pence": paid - owes, "late_dropout": late}]

    def _draft(self, trip: Trip, sheet: Ledger) -> dict:
        """The figures as they stand while the accounts are open."""
        heads: list[tuple[int, int]] = []
        for item in trip.going:
            heads.append((item.member_id, item.weight))
        if self.settings.late_dropout_pays:
            here = {member_id for member_id, _ in heads}
            for drop in sheet.late_drops:
                if drop["member_id"] in here:
                    continue
                spot = 0
                for at, (member_id, _) in enumerate(heads):
                    if member_id in drop.get("ahead", []):
                        spot = at + 1
                heads.insert(spot, (drop["member_id"], drop["heads"]))
        count = sum(max(0, number) for _, number in heads)
        sums: dict[int, list[int]] = {}
        for cost in sheet.costs:
            sums.setdefault(cost.paid_by, [0, 0])[1] += cost.amount_pence
            if cost.split:
                for member_id, part in split_parts(cost).items():
                    sums.setdefault(member_id, [0, 0])[0] += part
                continue
            if cost.shared_by:
                for member_id, part in self.shared_owes(trip, cost).items():
                    sums.setdefault(member_id, [0, 0])[0] += part
                continue
            if count == 0:
                continue
            usual = self._late_parts(trip, sheet, cost.amount_pence)
            if usual is not None:
                for member_id, part in usual.items():
                    sums.setdefault(member_id, [0, 0])[0] += part
                continue
            if self.rules.split is not sort_people:
                everyone = [member_id for member_id, number in heads for _ in range(number)]
                for member_id, part in zip(everyone, _checked(self.rules, cost.amount_pence, everyone)):
                    sums.setdefault(member_id, [0, 0])[0] += part
                continue
            each = cost.amount_pence // count
            spare = cost.amount_pence - each * count
            for member_id, number in heads:
                for _ in range(number):
                    sums.setdefault(member_id, [0, 0])[0] += each + (1 if spare > 0 else 0)
                    spare -= 1
        for member_id, moved in deposit_moves(trip).items():
            sums.setdefault(member_id, [0, 0])[1] += moved
        shares = []
        for member_id in sorted(sums):
            owes, paid = sums[member_id]
            shares.append({"member_id": member_id, "name": self._full(member_id), "owes_pence": owes,
                           "paid_pence": paid, "balance_pence": paid - owes,
                           "late_dropout": self._is_late(trip, sheet, member_id)})
        return {"total_pence": sum(cost.amount_pence for cost in sheet.costs), "shares": shares,
                "payments": self._sorted_rows(shares)}

    def publish(self, trip: Trip, pay_by: str | None = None) -> bool:
        sheet = self._sheet(trip, create=True)
        if sheet.settled is not None:
            return False
        if not trip.has_started(self.book.now):
            raise Refusal(409, "This trip has not started yet, so its accounts cannot be settled.",
                          "trip_not_started")
        figures = self._load_totals(trip, sheet)
        figures["pay_by"] = pay_by
        figures["late_told"] = []
        sheet.settled = figures
        names = [person.name for person in map(self.record.members.get, trip.contacts)
                 if person and person.active and person.organiser]
        for line in figures["payments"]:
            digits = str(line["amount_pence"]).zfill(3)
            payee = self.record.members.get(line["to"])
            self.book.rows.append(Entry(audit.OWE, line["from"], trip.id, {
                "amount": self.settings.currency_symbol + digits[:-2] + "." + digits[-2:],
                "payee": payee.name if payee else "Former member",
                "signed": " and ".join(names) if names else self.settings.club_name}))
        return True

    def mark_payment(self, trip: Trip, by: Member, body: dict) -> None:
        """Mark the payment from the caller (or, for an organiser, from `from`) to `to` as made."""
        sheet = self._sheet(trip)
        if sheet.settled is None:
            raise Refusal(409, "The costs of this trip are not settled yet.", "not_settled")
        target, payer = body.get("to"), body.get("from", by.id)
        if (isinstance(target, bool) or not isinstance(target, int) or isinstance(payer, bool)
                or not isinstance(payer, int)):
            raise bad_request("Please give the member paid, and for an organiser the member paying, by number.",
                              "payment_bad")
        if payer != by.id and not by.organiser:
            raise Refusal(403, "Only an organiser can mark someone else's payment as made.", "organisers_only")
        typed = any(key in body for key in ("amount", "foreign_amount", "currency", "rate"))
        undo = body.get("undo", False)
        if not isinstance(undo, bool):
            raise bad_request("`undo` must be true or false.", "undo_bad")
        if undo and typed:
            raise bad_request("Give either an amount or `undo`, not both.", "undo_and_amount")
        money = self._money(body, required=True) if typed else None
        if payer != by.id and not by.organiser:
            raise Refusal(403, "Only an organiser can mark someone else's payment as made.", "organisers_only")
        line = next((one for one in sheet.settled["payments"] if one["from"] == payer and one["to"] == target), None)
        if line is None:
            raise not_found("payment")
        if undo:
            made = parts.parts_of(line)
            if not made or (line.get("paid") and sum(one["amount_pence"] for one in made) < line["amount_pence"]):
                raise Refusal(409, "There is no part of this payment to take back.", "no_part")
            made.pop()
            line["parts"] = made
            line["paid"] = False
            return
        if money is None:
            line["paid"] = True
            return
        if line.get("paid"):
            raise Refusal(409, "This payment has been paid already.", "already_paid")
        amount = money["amount_pence"]
        if amount > parts.left_of(line):
            raise bad_request("That is more than is left of this payment.", "amount_too_much")
        line["parts"] = parts.parts_of(line) + [{"amount_pence": amount, "at": write_time(self.book.now)}]
        left = parts.left_of(line)
        if left == 0:
            line["paid"] = True
        recipient, payer_member = self.record.members.get(target), self.record.members.get(payer)
        symbol = self.settings.currency_symbol
        self.book.rows.append(Entry(audit.PART_PAID, target, trip.id, {
            "payer": payer_member.shown_to(recipient) if payer_member and recipient else "Former member",
            "paid": parts.text(amount, symbol), "left": parts.text(left, symbol)}))

    def rewind(self, trip: Trip) -> bool:
        sheet = self._sheet(trip)
        if sheet.settled is None:
            return False
        sheet.settled = None
        return True

    def cost_lines(self, trip: Trip, sheet: Ledger) -> list[int]:
        groups: list[tuple[int, int]] = [(item.member_id, item.weight) for item in trip.going]
        if self.settings.late_dropout_pays:
            for drop in sheet.late_drops:
                if trip.is_listed(drop["member_id"]):
                    continue
                before = [at for at, (member_id, _) in enumerate(groups) if member_id in drop.get("ahead", [])]
                groups.insert(max(before) + 1 if before else 0, (drop["member_id"], drop["heads"]))
        return [member_id for member_id, heads in groups for _ in range(heads)]

    def _is_late(self, trip: Trip, sheet: Ledger, member_id: int) -> bool:
        """They share the costs as a late drop-out: they left late, are not going, and the club says they pay."""
        return (self.settings.late_dropout_pays and not trip.is_listed(member_id)
                and any(drop["member_id"] == member_id for drop in sheet.late_drops))

    def _late_parts(self, trip: Trip, sheet: Ledger, amount: int) -> dict[int, int] | None:
        """What each person owes of a cost shared the usual way when late drop-outs owe only a part, or
        None when the usual sum is the whole story."""
        percent = self.settings.late_dropout_percent
        if percent >= 100 or not self.settings.late_dropout_pays:
            return None
        people = self.cost_lines(trip, sheet)
        late = {person for person in people if self._is_late(trip, sheet, person)}
        staying = [person for person in people if person not in late]
        if not late or not staying:
            return None
        today: dict[int, int] = {}
        for person, part in zip(people, _checked(self.rules, amount, people)):
            today[person] = today.get(person, 0) + part
        owes: dict[int, int] = {}
        for person in late:
            part = (today.get(person, 0) * percent + 50) // 100
            if part:
                owes[person] = part
        rest = amount - sum(owes.values())
        for person, part in zip(staying, _checked(self.rules, rest, staying)):
            owes[person] = owes.get(person, 0) + part
        return owes

    def _load_totals(self, trip: Trip, sheet: Ledger) -> dict:
        people = self.cost_lines(trip, sheet)
        owes: dict[int, int] = {}
        paid: dict[int, int] = {}
        for cost in sheet.costs:
            paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
            if cost.split:
                for member_id, part in split_parts(cost).items():
                    owes[member_id] = owes.get(member_id, 0) + part
                continue
            if cost.shared_by:
                for member_id, part in self.shared_owes(trip, cost).items():
                    owes[member_id] = owes.get(member_id, 0) + part
                continue
            if not people:
                continue
            usual = self._late_parts(trip, sheet, cost.amount_pence)
            if usual is not None:
                for person, part in usual.items():
                    owes[person] = owes.get(person, 0) + part
                continue
            for person, part in zip(people, _checked(self.rules, cost.amount_pence, people)):
                owes[person] = owes.get(person, 0) + part
        for member_id, moved in deposit_moves(trip).items():
            paid[member_id] = paid.get(member_id, 0) + moved
        shares = [{"member_id": member_id, "name": self._full(member_id),
                   "owes_pence": owes.get(member_id, 0), "paid_pence": paid.get(member_id, 0),
                   "balance_pence": paid.get(member_id, 0) - owes.get(member_id, 0),
                   "late_dropout": self._is_late(trip, sheet, member_id)}
                  for member_id in sorted(set(owes) | set(paid))]
        return {"total_pence": sum(cost.amount_pence for cost in sheet.costs), "shares": shares,
                "payments": self._sorted_rows(shares)}

    def _sorted_rows(self, shares: list[dict]) -> list[dict]:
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
        symbol = self.settings.currency_symbol
        return [{"from": p["from"], "from_name": self._full(p["from"]), "paid": False, "to": p["to"],
                 "to_name": self._full(p["to"]), "amount_pence": p["amount_pence"],
                 "amount": read_amount(p["amount_pence"], symbol)} for p in planned]

    # ----- checks --------------------------------------------------------------------------------

    def _may_see(self, trip: Trip, viewer: Member) -> None:
        if viewer.organiser or trip.is_listed(viewer.id) or self._shares_a_cost(trip, viewer):
            return
        if self.settings.late_dropout_pays:
            for drop in self._sheet(trip).late_drops:
                if drop["member_id"] == viewer.id:
                    return
        raise Refusal(403, "Only people who went on this trip can see its costs.", "not_on_trip")

    def _shares_a_cost(self, trip: Trip, viewer: Member) -> bool:
        sheet = self.record.ledgers.get(trip.id)
        return sheet is not None and any(cost.shared_by and viewer.id in cost.shared_by for cost in sheet.costs)

    def _slot(self, trip: Trip, by: Member, cost_id: int) -> tuple[Ledger, Cost]:
        sheet = self._sheet(trip, create=True)
        cost = sheet.cost(cost_id)
        if cost is None:
            raise not_found("cost")
        if not (by.organiser or cost.entered_by == by.id):
            raise Refusal(403, "You can only change a cost that you recorded yourself.", "not_your_cost")
        self._refuse_if_closed(sheet)
        return sheet, cost

    def _refuse_if_closed(self, sheet: Ledger) -> None:
        if sheet.settled is not None:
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

    def _sheet(self, trip: Trip, create: bool = False) -> Ledger:
        if create:
            return self.record.ledgers.setdefault(trip.id, Ledger())
        return self.record.ledgers.get(trip.id) or Ledger()

    def _note(self, sheet: Ledger, by: Member, action: str, cost_id: int, before: Cost | None,
              after: Cost | None) -> None:
        """nothing is overwritten without a trace; a deleted cost leaves the list but not the record."""
        sheet.log.append({"at": write_time(self.book.now), "by": by.email, "action": action,
                          "cost_id": cost_id, "before": _as_seen(before), "after": _as_seen(after)})

    def _full(self, member_id: int) -> str:
        member = self.record.member(member_id)
        return member.name if member else "Former member"

    # ----- who shares a cost -------------------------------------------------------------------

    def people_sharing(self, trip: Trip) -> list[int]:
        """One entry per person who shares the costs of a trip, in sign-up order: a member, then their
        guest, then those who dropped out late. `settle` divides each cost among this list."""
        people = []
        for booking in trip.going:
            people.append(booking.member_id)
            people.extend([booking.member_id] * len(booking.guests))
        if self.settings.late_dropout_pays:
            for drop in self._sheet(trip).late_drops:
                if drop["member_id"] not in people:
                    people.extend([drop["member_id"]] * drop["heads"])
        return people

    def share_of(self, trip: Trip, member_id: int, amount_pence: int) -> int:
        """What one member owes of one cost, their guest's part included."""
        people = self.people_sharing(trip)
        if not people:
            return 0
        return round_pence(Fraction(amount_pence * people.count(member_id), len(people)))


def _as_seen(cost: Cost | None) -> dict | None:
    if cost is None:
        return None
    return {"description": cost.description, "amount_pence": cost.amount_pence, "paid_by": cost.paid_by,
            "category": cost.category, "split": cost.split, "shared_by": cost.shared_by}


# ----- the catalogue ------------------------------------------------------------------------------

BUILT_IN = {
    audit.LOGIN: ("Your link to log in to $club_name",
                  "Hello $name,\n\nHere is your link to log in:\n\n$link\n\n"
                  "It works for 7 days, as often as you like.\n\n$signed\n"),
    audit.REMINDER: ("Reminder: $trip_title on $trip_time",
                     "Hello $name,\n\nThis is a reminder that you have a place on $trip_title, "
                     "$trip_time.$walk\n\nIf you can no longer come, please drop out so someone waiting "
                     "can have your place.\n\n$signed\n"),
    audit.MOVED_UP: ("You have a place on $trip_title",
                     "Hello $name,\n\nA place came free and it is yours: you are going on $trip_title, "
                     "$trip_time.\n\nIf you can no longer come, please drop out.\n\n$signed\n"),
    audit.BOOKED: ("You are signed up for $trip_title",
                   "Hello $name,\n\nAn organiser has signed you up for $trip_title, $trip_time. "
                   "You have a place.\n\n$signed\n"),
    audit.PUT_ON_WAITING: ("You are on the waiting list for $trip_title",
                           "Hello $name,\n\nAn organiser has put you on the waiting list for $trip_title, "
                           "$trip_time. You are number $position.\n\n$signed\n"),
    audit.DROPPED: ("You are no longer signed up for $trip_title",
                    "Hello $name,\n\nAn organiser has taken you off $trip_title, $trip_time.\n\n$signed\n"),
    audit.HELD_OFFER: ("A place on $trip_title is held for you",
                       "Hello $name,\n\nOne place has come free on $trip_title, $trip_time. It is held for "
                       "you until $until. There is room for you but not your guest.\n\n$signed\n"),
    audit.OPEN_OFFER: ("A place has come free on $trip_title",
                       "Hello $name,\n\nA place has come free on $trip_title, $trip_time. Everyone waiting "
                       "has been told; the first to accept it gets it.\n\n$signed\n"),
    audit.PLACE_TAKEN: ("The place on $trip_title has gone",
                        "Hello $name,\n\nThe place that came free on $trip_title has been taken. "
                        "You are still on the waiting list.\n\n$signed\n"),
    audit.PLACE_FREE: ("A place has come free on $trip_title",
                       "Hello $name,\n\nA place has come free on $trip_title, $trip_time.\n\n$signed\n"),
    audit.REOPENED: ("$trip_title is back on",
                     "Hello $name,\n\n$trip_title, $trip_time, is back on after all.$take_again\n\n$signed\n"),
    audit.CANCELLED: ("$trip_title is cancelled",
                      "Hello $name,\n\n$trip_title, $trip_time, has been cancelled.$no_longer\n\n$signed\n"),
    audit.CHANGED: ("$trip_title has changed",
                    "Hello $name,\n\nThe details of $trip_title have changed. It is now on $trip_time."
                    "\n\n$signed\n"),
    audit.EMPTY_PLACE: ("A place on $trip_title is still empty",
                        "Hello $name,\n\n$trip_title, $trip_time, still has $free_places empty place(s) "
                        "and $waiting_count people waiting. Nobody has taken it yet.\n\n$club_name\n"),
    audit.NO_BED: ("No bed for $person on $trip_title",
                   "Hello $name,\n\n$person is going on $trip_title, $trip_time, but the rooms are full and "
                   "they have no bed yet.\n\n$club_name\n"),
    audit.LEADER_NAMED: ("You are leading $trip_title",
                         "Hello $name,\n\nYou have been named the leader of $trip_title, $trip_time.\n\n$signed\n"),
    audit.LEADER_GONE: ("$person is no longer going on $trip_title",
                        "Hello $name,\n\n$person was leading $trip_title, $trip_time, but is no longer going, "
                        "so the trip has no leader now.\n\n$club_name\n"),
    audit.MESSAGE: ("Message about $trip_title",
                    "Hello $name,\n\n$sender writes about $trip_title, $trip_time:\n\n$text\n\n$signed\n"),
    audit.CAR_RIDER: ("A change to the lift you offered to $trip_title",
                      "Hello $name,\n\n$rider $change for $trip_title, $trip_time.\n\n$signed\n"),
    audit.CAR_GONE: ("Your lift to $trip_title is gone",
                     "Hello $name,\n\nThe lift to $trip_title, $trip_time, that was to leave from $leaving_from "
                     "at $leaves_at has been taken away, so you no longer have a seat in it.\n\n$signed\n"),
    **CABIN_WORDING,
    audit.PAY_LATE: ("Please pay what you owe for $trip_title",
                     "Hello $name,\n\nThe date to pay for $trip_title, $trip_time, has passed and we have not "
                     "had word that you have paid. You owe: $payments.\n\n$signed\n"),
    audit.PAY_LATE_CONTACTS: ("$person has not paid for $trip_title",
                              "Hello $name,\n\nThe date to pay for $trip_title, $trip_time, has passed and "
                              "$person has not paid: $payments.\n\n$club_name\n"),
    audit.DEPOSIT_LATE: ("Your deposit for $trip_title is still due",
                         "Hello $name,\n\nThe last day to pay the deposit for $trip_title, $trip_time, has "
                         "passed and $amount of it is still missing. Please pay it as soon as you can.\n\n$signed\n"),
    audit.DEPOSIT_LATE_CONTACTS: ("$person's deposit for $trip_title is short",
                                  "Hello $name,\n\nThe last day to pay the deposit for $trip_title, $trip_time, "
                                  "has passed and $person is still $amount short.\n\n$club_name\n"),
    audit.JOINING_NOTE: ("Joining note for $trip_title", "$note\n"),
    audit.BOARD: ("A new notice for $trip_title",
                  "Hello $name,\n\n$writer put up a notice on the board for $trip_title:\n\n$text\n\n$signed\n"),
    audit.PART_PAID: ("$payer has paid part of what they owe you for $trip_title",
                      "Hello $name,\n\n$payer has paid you part of what they owe you for $trip_title.\n\n"
                      "Paid: $paid\nStill to come: $left\n\n$signed\n"),
    audit.LEADER_THANKS: ("Thank you for leading $trip_title",
                          "Hello $name,\n\nThank you for leading $trip_title, $trip_time.\n\n$figures\n\n$signed\n"),
    audit.KIT_LATE: ("Please bring back the kit from $trip_title",
                     "Hello $name,\n\nYou still have kit from $trip_title, $trip_time. Please bring it back:"
                     "\n\n$lines\n\n$signed\n"),
    audit.MISSING: ("What we still need from you for $trip_title",
                    "Hello $name,\n\nFor $trip_title, $trip_time, we still need:\n\n$lines\n\n$signed\n"),
    audit.PLACE_GIVEN: ("$giver has offered you a place on $trip_title",
                        "Hello $name,\n\n$giver cannot come on $trip_title, $trip_time, and has offered you "
                        "their place. Take it if you would like it; until you do, nothing changes.\n\n$signed\n"),
    audit.PLACE_TAKEN_OVER: ("$taker has taken your place on $trip_title",
                             "Hello $name,\n\n$taker has taken the place you gave on $trip_title, $trip_time. "
                             "You are no longer going.\n\n$signed\n"),
    audit.GUEST_OFF: ("Your guest is off $trip_title",
                      "Hello $name,\n\nAn organiser has taken your guest $guest off your booking for $trip_title, "
                      "$trip_time.\n\n$signed\n"),
    audit.OVER_BUDGET: ("$trip_title is over its budget",
                        "Hello $name,\n\nThe costs of $trip_title, $trip_time, have gone over its budget.\n\n"
                        "Spent: $spent\nPlanned: $planned\n\n$signed\n"),
    audit.SIGNUPS_OPEN: ("Sign-ups are open for $trip_title",
                         "Hello $name,\n\nYou asked to be told: sign-ups are now open for $trip_title, $trip_time.\n\n$signed\n"),
    audit.DUTY: ("Duty on $trip_title",
                 "Hello $name,\n\nAn organiser has $action $duty on $trip_title, $trip_time.\n\n$signed\n"),
    audit.DROPOUT_ALERT: ("$person has dropped out of $trip_title",
                          "Hello $name,\n\n$report\n\n$signed\n"),
    audit.LOW_STARS: ("Low rating for $trip_title",
                      "Hello $name,\n\nSomeone gave $trip_title, $trip_time, one or two stars.\n\n$report\n\n$signed\n"),
    audit.TOO_FEW: ("Too few people for $trip_title",
                    "Hello $name,\n\n$trip_title, $trip_time, is short of people.\n\n$report\n\n$signed\n"),
    audit.TRANSFERRED: ("You have been moved to $trip_title",
                        "Hello $name,\n\nAn organiser has moved you from $old_trip to $trip_title, $trip_time. "
                        "You are $state.\n\n$signed\n"),
    audit.TRIP_SHEET: ("Trip sheet for $trip_title", "$sheet\n"),
    audit.OWE: ("You owe $amount for $trip_title",
                "Hello $name,\n\nThe costs of $trip_title, $trip_time, are settled. Please pay $payee "
                "$amount.\n\n$signed\n"),
}

BUILT_IN.update(MEAL_WORDING)


class Catalogue:
    """One text file per kind in `templates/`, read at start: a `Subject:` line, a blank line, then the
    body. A file with no `Subject:` line is all body. A missing file uses the text above."""

    def __init__(self, texts: dict[str, tuple[str, str]]):
        self._texts = texts

    @classmethod
    def read(cls, folder: Path) -> Catalogue:
        texts = dict(BUILT_IN)
        for kind in audit.KINDS:
            path = folder / f"{kind}.txt"
            if path.is_file():
                texts[kind] = _split_template(path.read_text(encoding="utf-8"), BUILT_IN[kind][0])
        return cls(texts)

    def lookup(self, kind: str, fields: dict) -> tuple[str, str]:
        subject, body = self._texts[kind]
        return Template(subject).safe_substitute(fields), Template(body).safe_substitute(fields)


def _split_template(text: str, built_in_subject: str) -> tuple[str, str]:
    first_line, _, rest = text.partition("\n")
    if not first_line.lower().startswith("subject:"):
        return built_in_subject, text
    return first_line.split(":", 1)[1].strip(), rest.lstrip("\n")


# ----- the counter --------------------------------------------------------------------------------

class OutboxFolder:
    """Writes each mail as one JSON file; names are unique and sort in the order mail was sent."""

    def __init__(self, folder: Path):
        self.folder = folder
        self._counter = itertools.count(1)
        self._last_stamp = 0
        self._guard = threading.Lock()

    def send(self, message: dict) -> None:
        name = self._next_name(message["kind"])
        os.makedirs(self.folder, exist_ok=True)
        draft = self.folder / f".{name}.part"
        with open(draft, "w", encoding="utf-8") as file:
            json.dump(message, file, indent=2)
            file.flush()
            os.fsync(file.fileno())
        os.replace(draft, self.folder / name)

    def _next_name(self, kind: str) -> str:
        with self._guard:
            self._last_stamp = max(time.time_ns(), self._last_stamp + 1)
            return f"{self._last_stamp:020d}-{next(self._counter):06d}-{kind}.json"


def choose_delivery(data_dir: Path, mail_sender: str | None) -> Callable[[dict], None]:
    if not mail_sender:
        return OutboxFolder(data_dir / "outbox").send
    try:
        module = importlib.import_module(mail_sender)
    except Exception:
        raise StartupProblem(f"The mail sender module {mail_sender} could not be loaded.")
    if not callable(getattr(module, "send", None)):
        raise StartupProblem(f"The mail sender module {mail_sender} has no send function.")
    return module.send


class Slip(dict):
    """A mail as it is sent; what it is about is kept beside it, out of what is delivered."""
    member_id: int | None = None
    trip_id: int | None = None
    row: int = -1


MAIL_DAYS = 90


class Counter:
    def __init__(self, texts: Catalogue, settings: ClubSettings, first_organiser: str | None,
                 deliver: Callable[[dict], None]):
        self.texts = texts
        self.settings = settings
        self.first_organiser = first_organiser
        self.deliver = deliver

    def count(self, record: ClubRecord, rows: list[Entry], now: datetime) -> list[dict]:
        slips = []
        for number, row in enumerate(rows):
            seen = set()
            for slip in self._slips(record, row):
                key = (trim_key(slip["to"]), slip["subject"], slip["body"])
                if key not in seen:  # an address is mailed once for one row
                    seen.add(key)
                    slip.trip_id = row.trip_id
                    slip.row = number
                    slips.append(slip)
        return slips

    def send_all(self, record: ClubRecord, slips: list[dict], now: datetime) -> None:
        kept: dict[tuple, dict] = {}
        for slip in slips:
            good = True
            try:
                self.deliver(slip)
            except Exception as problem:
                good = False
                record.mail_failures.append({"at": write_time(now), "error": str(problem) or type(problem).__name__,
                                             "message": dict(slip)})
            if slip.member_id is None or slip["kind"] == audit.LOGIN:
                continue
            key = (slip.member_id, slip.row, slip["kind"], slip["subject"], slip["body"])
            if key in kept:  # the same mail to a second address of the same person
                kept[key]["sent"] = kept[key]["sent"] or good
                continue
            record.mail_next = max(record.mail_next, max((one["id"] for one in record.mailbox), default=0) + 1)
            kept[key] = {"id": record.mail_next, "member_id": slip.member_id, "at": write_time(now),
                         "kind": slip["kind"], "trip_id": slip.trip_id, "subject": slip["subject"],
                         "body": slip["body"], "reply_to": list(slip["reply_to"]), "sent": good}
            record.mail_next += 1
            record.mailbox.append(kept[key])

    def _slips(self, record: ClubRecord, row: Entry) -> list[dict]:
        trip = record.trips.get(row.trip_id) if row.trip_id is not None else None
        if row.kind == audit.LOGIN:
            back = self.settings.club_contact or self.first_organiser
            return [self._slip(row.kind, row.address, [back] if back else [], row.details)]
        if row.kind in audit.CONTACT_KINDS:
            return self._board(record, trip, row)
        member = record.member(row.member_id)
        if member is None:
            return []
        if row.kind in audit.ROOM_OR_MEAL_KINDS and trip is not None and not (
                trip.is_going(member.id) or member.id in trip.contacts):
            return []
        fields = {"name": member.name, **self._cells(record, trip, row, member)}
        return self._both(member, self._default_headers(record, trip), row.kind, fields)

    def _both(self, member: Member, back: list[str], kind: str, fields: dict) -> list[dict]:
        """One slip to each of a member's addresses."""
        slips = [self._slip(kind, member.email, back, fields)]
        if member.second_email and trim_key(member.second_email) != trim_key(member.email):
            slips.append(self._slip(kind, member.second_email, back, fields))
        for slip in slips:
            slip.member_id = member.id
        return slips

    def _board(self, record: ClubRecord, trip: Trip, row: Entry) -> list[dict]:
        """A mail to the trip's contacts, one each."""
        people = []
        for member_id in trip.contacts:
            person = record.members.get(member_id)
            if person is not None and person.organiser and person.active:
                people.append(person)
        sent_on = False
        caller = None
        if row.skip is not None and any(person.id == row.skip for person in people):
            caller = record.members.get(row.skip)
            people = [person for person in people if person.id != row.skip]
            sent_on = not people  # the caller was the only one; the club hears of it instead
        guests = [item for item in trip.going if item.guest_name]
        fields = {
            "trip_title": trip.title,
            "free_places": trip.free_places(),
            "waiting_count": len(trip.waiting),
            "signed": " and ".join(person.name for person in people) if people else self.settings.club_name,
            **row.details,
        }
        slips = []
        for person in people:
            slips.extend(self._both(person, [p.email for p in people], row.kind,
                                    {**fields, "name": person.name, "trip_time": self.when(person, trip.starts_at, trip)}))
        if slips:
            return slips
        fallback = self.settings.club_contact or self.first_organiser
        if not fallback:
            return []
        if sent_on and caller is not None and trim_key(fallback) in (
                trim_key(caller.email), trim_key(caller.second_email or "")):
            return []  # the caller's own address: nobody gets it
        slip = self._slip(row.kind, fallback, [fallback],
                          {**fields, "trip_time": self.when(None, trip.starts_at, trip)})
        if sent_on and row.kind != audit.LOW_STARS:
            slip["body"] = slip["body"].rstrip("\n") + "\n\n" + SENT_ON
        return [slip]

    def when(self, member: Member | None, moment: datetime, trip: Trip | None = None) -> str:
        """A time the way this member reads it; a time of a trip with a zone of its own is written there."""
        if trip is not None and trip.timezone:
            return trip_time_text(trip, member, moment, self.settings.zone)
        return time_for_member(member, moment, self.settings.zone)

    def _slip(self, kind: str, to: str, back: list[str], fields: dict) -> dict:
        fields = {"club_name": self.settings.club_name, "signed": self.settings.club_name, "name": "",
                  **fields}
        subject, body = self.texts.lookup(kind, fields)
        return Slip({"to": to, "subject": subject, "body": body, "kind": kind, "reply_to": back})

    def _cells(self, record: ClubRecord, trip: Trip | None, row: Entry, member: Member) -> dict:
        details = {key: self.when(member, value, trip if key == "leaves_at" else None) if isinstance(value, datetime) else value
                   for key, value in row.details.items()}
        if trip is None:
            return details
        if row.kind == audit.JOINING_NOTE:
            from . import note
            details = {**details, "note": note.text(record, trip, member, self.when)}
        details = dict(details)
        gone, again = details.pop("freed", None), details.pop("take_back", None)
        return {
            "no_longer": f"\n\nNo longer yours: {gone}" if gone else "",
            "take_again": "\n\nPlease take your kit, lift and duties again." if again else "",
            "trip_title": trip.title,
            "trip_time": self.when(member, trip.starts_at, trip),
            "free_places": trip.free_places(),
            "waiting_count": len(trip.waiting),
            "signed": self._footer_check(record, trip),
            "walk": "\n\nWalk: " + trip.walk_text() if trip.walk_text() else "",
            **details,
        }

    def _footer_check(self, record: ClubRecord, trip: Trip) -> str:
        names = [person.name for person in self._watchers(record, trip)]
        return " and ".join(names) if names else self.settings.club_name

    def _default_headers(self, record: ClubRecord, trip: Trip | None) -> list[str]:
        if trip is not None:
            addresses = [person.email for person in self._watchers(record, trip)]
            if addresses:
                return addresses
        if self.settings.club_contact:
            return [self.settings.club_contact]
        return [self.first_organiser] if self.first_organiser else []

    def _watchers(self, record: ClubRecord, trip: Trip) -> list:
        found = [within_quota(record, member_id) for member_id in trip.contacts]
        return [person for person in found if person]

    # ----- the trip's contacts -------------------------------------------------------------------

    def contacts_to_tell(self, record: ClubRecord, trip: Trip) -> list[str]:
        """The addresses a mail to a trip's contacts goes to: each contact who is still in the club, else
        the club contact, else the first organiser."""
        found = []
        for member_id in trip.contacts:
            member = record.member(member_id)
            if member is not None and member.active and member.email not in found:
                found.append(member.email)
        if found:
            return found
        fallback = self.settings.club_contact or self.first_organiser
        return [fallback] if fallback else []

    def reply_to(self, record: ClubRecord, trip: Trip | None) -> list[str]:
        """Replies go to whoever would be told about the trip."""
        if trip is None:
            return [self.settings.club_contact or self.first_organiser or NO_REPLY]
        return self.contacts_to_tell(record, trip)
