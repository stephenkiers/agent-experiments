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

import importlib
import itertools
import json
import os
import re
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from string import Template
from typing import Callable

from . import audit
from .audit import Entry
from .cabin_words import CABIN_WORDING
from .clock import format_row, write_time
from .ledger import Cost, Ledger
from .limits import within_quota
from .meal_words import BUILT_IN as MEAL_WORDING
from .records import ClubRecord, Member, Trip
from .refusals import Refusal, bad_request, not_found
from .settings import DAY_WORDS, ROW_SHAPES, ClubSettings, ServerSettings, StartupProblem

CLUB = "club"
NO_REPLY = "no-reply@club.example"


# ----- text ---------------------------------------------------------------------------------------

_TYPED = re.compile(r"(?:[£€$]\s*)?(\d+)(?:[.,](\d{1,2}))?")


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


def round_pence(value: float) -> int:
    """A sum of money worked out from another one, as whole pence: to the nearest penny, half a penny
    going up. The costs and the shares of them are rounded here."""
    whole = int(value)
    if value - whole >= 0.5:
        return whole + 1
    return whole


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
        if body.get("amount") is None:
            raise bad_request("Please give the amount of the cost.", "amount_required")
        try:
            amount = clean_text(body["amount"])
        except BadAmount as problem:
            raise bad_request(str(problem), "amount_bad")
        if amount < 1:
            raise bad_request("The amount must be more than nothing.", "amount_bad")
        paid_by = self._who_paid(by, body.get("paid_by"))
        cost = Cost(sheet.next_cost_id, description.strip(), amount, paid_by.id, by.id, write_time(self.book.now))
        sheet.next_cost_id += 1
        sheet.costs.append(cost)
        self._note(sheet, by, "added", cost.id, None, cost)
        return {"id": cost.id}

    def move_slot(self, trip: Trip, by: Member, cost_id: int, body: dict) -> dict:
        sheet, cost = self._slot(trip, by, cost_id)
        before = Cost(cost.id, cost.description, cost.amount_pence, cost.paid_by, cost.entered_by, cost.at)
        if "description" in body or "amount" in body:
            words = body.get("description", cost.description)
            if not isinstance(words, str) or not words.strip():
                raise bad_request("Please say what the cost was for.", "description_required")
            typed = body["amount"] if "amount" in body else cost.amount_pence / 100
            if typed is None:
                raise bad_request("Please give the amount of the cost.", "amount_required")
            if isinstance(typed, bool) or not isinstance(typed, (str, int, float)):
                raise bad_request("Please give the amount as pounds and pence, such as 12.50.", "amount_bad")
            found = re.fullmatch(r"([£€$]\s*)?(\d+)([.,]\d\d?)?", str(typed).strip())
            if found is None:
                raise bad_request("The amount must be pounds and pence such as 12.50, with at most two "
                                  "figures after the point.", "amount_bad")
            small = (found.group(3) or ".00")[1:]
            whole = 100 * int(found.group(2)) + int(small) * (10 if len(small) == 1 else 1)
            if whole < 1:
                raise bad_request("The amount must be more than nothing.", "amount_bad")
            cost.description, cost.amount_pence = words.strip(), whole
        if "paid_by" in body:
            cost.paid_by = self._who_paid(by, body["paid_by"]).id
        self._note(sheet, by, "changed", cost.id, before, cost)
        return {}

    def drop_slot(self, trip: Trip, by: Member, cost_id: int) -> dict:
        sheet, cost = self._slot(trip, by, cost_id)
        sheet.costs.remove(cost)
        self._note(sheet, by, "deleted", cost.id, cost, None)
        return {}

    def slots(self, trip: Trip, viewer: Member) -> dict:
        self._may_see(trip, viewer)
        sheet = self._sheet(trip)
        symbol = self.settings.currency_symbol
        lines, running = [], 0
        for cost in sheet.costs:
            running += cost.amount_pence
            payer = self.record.member(cost.paid_by)
            if payer is None:
                name = "Former member"
            else:
                name = payer.name if viewer.organiser else payer.phone_label
            lines.append({"id": cost.id, "description": cost.description, "amount_pence": cost.amount_pence,
                          "paid_by": cost.paid_by, "entered_by": cost.entered_by, "at": cost.at,
                          "amount": ROW_SHAPES["sum"] % (symbol, *divmod(cost.amount_pence, 100)),
                          "paid_by_name": name})
        return {"trip_id": trip.id, "settled": sheet.settled is not None, "total_pence": running, "costs": lines}

    def history(self, trip: Trip) -> dict:
        return {"log": list(self._sheet(trip).log)}

    # ----- overview ------------------------------------------------------------------------------

    def overview(self, trip: Trip, viewer: Member) -> dict:
        if not viewer.organiser and viewer.id not in [item.member_id for item in trip.going]:
            late = [drop["member_id"] for drop in self._sheet(trip).late_drops]
            if not self.settings.late_dropout_pays or viewer.id not in late:
                raise Refusal(403, "Only people who went on this trip can see its costs.", "not_on_trip")
        sheet = self._sheet(trip)
        figures = sheet.settled if sheet.settled is not None else self._draft(trip, sheet)
        reply = {"trip_id": trip.id, "settled": sheet.settled is not None, "total_pence": figures["total_pence"]}
        if viewer.organiser:
            reply["shares"], reply["payments"] = figures["shares"], figures["payments"]
            return reply
        if sheet.settled is None and self.rules.split is sort_people:
            reply["shares"] = self._own_line(trip, sheet, viewer)
        else:
            reply["shares"] = [share for share in figures["shares"] if share["member_id"] == viewer.id]
        reply["payments"] = []
        for line in figures["payments"]:
            if viewer.id != line["from"] and viewer.id != line["to"]:
                continue
            line = dict(line)
            for end in ("from", "to"):
                person = self.record.members.get(line[end])
                shown = "Former member"
                if person is not None:
                    bits = person.name.split()
                    shown = person.name.strip() if len(bits) <= 1 else bits[0] + " " + bits[-1][:1] + "."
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
            for spot in spots:
                owes += (cost.amount_pence + len(queue) - 1 - spot) // len(queue)
        if not sheet.costs or not (spots or any(cost.paid_by == viewer.id for cost in sheet.costs)):
            return []
        return [{"member_id": viewer.id, "name": viewer.name, "owes_pence": owes, "paid_pence": paid,
                 "balance_pence": paid - owes}]

    def _draft(self, trip: Trip, sheet: Ledger) -> dict:
        """The figures as they stand while the accounts are open."""
        heads: list[tuple[int, int]] = []
        for item in trip.going:
            heads.append((item.member_id, 1 + (1 if item.guest_name else 0)))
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
            if count == 0:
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
        shares = []
        for member_id in sorted(sums):
            owes, paid = sums[member_id]
            shares.append({"member_id": member_id, "name": self._full(member_id), "owes_pence": owes,
                           "paid_pence": paid, "balance_pence": paid - owes})
        return {"total_pence": sum(cost.amount_pence for cost in sheet.costs), "shares": shares,
                "payments": self._sorted_rows(shares)}

    def publish(self, trip: Trip) -> bool:
        sheet = self._sheet(trip, create=True)
        if sheet.settled is not None:
            return False
        if not trip.has_started(self.book.now):
            raise Refusal(409, "This trip has not started yet, so its accounts cannot be settled.",
                          "trip_not_started")
        figures = self._load_totals(trip, sheet)
        sheet.settled = figures
        there = trip.starts_at.astimezone(self.settings.zone)
        when = f"{there:%A} {there.day} {DAY_WORDS[1].split()[there.month - 1]} {there:%Y} at {there:%H:%M}"
        names = [person.name for person in map(self.record.members.get, trip.contacts)
                 if person and person.active and person.organiser]
        for line in figures["payments"]:
            digits = str(line["amount_pence"]).zfill(3)
            payee = self.record.members.get(line["to"])
            self.book.rows.append(Entry(audit.OWE, line["from"], trip.id, {
                "amount": self.settings.currency_symbol + digits[:-2] + "." + digits[-2:],
                "payee": payee.name if payee else "Former member",
                "trip_time": when,
                "signed": " and ".join(names) if names else self.settings.club_name}))
        return True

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

    def _load_totals(self, trip: Trip, sheet: Ledger) -> dict:
        people = self.cost_lines(trip, sheet)
        owes: dict[int, int] = {}
        paid: dict[int, int] = {}
        for cost in sheet.costs:
            paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
            if not people:
                continue
            for person, part in zip(people, _checked(self.rules, cost.amount_pence, people)):
                owes[person] = owes.get(person, 0) + part
        shares = [{"member_id": member_id, "name": self._full(member_id),
                   "owes_pence": owes.get(member_id, 0), "paid_pence": paid.get(member_id, 0),
                   "balance_pence": paid.get(member_id, 0) - owes.get(member_id, 0)}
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
        return [{"from": p["from"], "from_name": self._full(p["from"]), "to": p["to"],
                 "to_name": self._full(p["to"]), "amount_pence": p["amount_pence"],
                 "amount": read_amount(p["amount_pence"], symbol)} for p in planned]

    # ----- checks --------------------------------------------------------------------------------

    def _may_see(self, trip: Trip, viewer: Member) -> None:
        if viewer.organiser or trip.is_listed(viewer.id):
            return
        if self.settings.late_dropout_pays:
            for drop in self._sheet(trip).late_drops:
                if drop["member_id"] == viewer.id:
                    return
        raise Refusal(403, "Only people who went on this trip can see its costs.", "not_on_trip")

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
            if booking.guest_name:
                people.append(booking.member_id)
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
        return round_pence(amount_pence * people.count(member_id) / len(people))


def _as_seen(cost: Cost | None) -> dict | None:
    if cost is None:
        return None
    return {"description": cost.description, "amount_pence": cost.amount_pence, "paid_by": cost.paid_by}


# ----- the catalogue ------------------------------------------------------------------------------

BUILT_IN = {
    audit.LOGIN: ("Your link to log in to $club_name",
                  "Hello $name,\n\nHere is your link to log in:\n\n$link\n\n"
                  "It works for 7 days, as often as you like.\n\n$signed\n"),
    audit.REMINDER: ("Reminder: $trip_title on $trip_time",
                     "Hello $name,\n\nThis is a reminder that you have a place on $trip_title, "
                     "$trip_time.\n\nIf you can no longer come, please drop out so someone waiting "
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
    audit.CANCELLED: ("$trip_title is cancelled",
                      "Hello $name,\n\n$trip_title, $trip_time, has been cancelled.\n\n$signed\n"),
    audit.CHANGED: ("$trip_title has changed",
                    "Hello $name,\n\nThe details of $trip_title have changed. It is now on $trip_time."
                    "\n\n$signed\n"),
    audit.EMPTY_PLACE: ("A place on $trip_title is still empty",
                        "Hello $name,\n\n$trip_title, $trip_time, still has $free_places empty place(s) "
                        "and $waiting_count people waiting. Nobody has taken it yet.\n\n$club_name\n"),
    **CABIN_WORDING,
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


class Counter:
    def __init__(self, texts: Catalogue, settings: ClubSettings, first_organiser: str | None,
                 deliver: Callable[[dict], None]):
        self.texts = texts
        self.settings = settings
        self.first_organiser = first_organiser
        self.deliver = deliver

    def count(self, record: ClubRecord, rows: list[Entry], now: datetime) -> list[dict]:
        slips = []
        for row in rows:
            slips.extend(self._slips(record, row))
        return slips

    def send_all(self, record: ClubRecord, slips: list[dict], now: datetime) -> None:
        for slip in slips:
            try:
                self.deliver(slip)
            except Exception as problem:
                record.mail_failures.append({"at": write_time(now), "error": str(problem) or type(problem).__name__,
                                             "message": slip})

    def _slips(self, record: ClubRecord, row: Entry) -> list[dict]:
        trip = record.trips.get(row.trip_id) if row.trip_id is not None else None
        if row.kind == audit.LOGIN:
            back = self.settings.club_contact or self.first_organiser
            return [self._slip(row.kind, row.address, [back] if back else [], row.details)]
        if row.kind == audit.EMPTY_PLACE:
            return self._board(record, trip, row)
        member = record.member(row.member_id)
        if member is None:
            return []
        fields = {"name": member.name, **self._cells(record, trip, row)}
        if row.kind == audit.REMINDER:
            local = trip.starts_at.astimezone(self.settings.zone)
            day, month = local.strftime("%A|%B").split("|")
            clock = local.time().isoformat("minutes")
            fields["trip_time"] = "{} {} {} {:%Y} at {}".format(day, local.day, month, local, clock)
        return [self._slip(row.kind, member.email, self._default_headers(record, trip), fields)]

    def _board(self, record: ClubRecord, trip: Trip, row: Entry) -> list[dict]:
        people = []
        for member_id in trip.contacts:
            person = record.members.get(member_id)
            if person is not None and person.organiser and person.active:
                people.append(person)
        to = [person.email for person in people]
        if not to and self.settings.club_contact:
            to = [self.settings.club_contact]
        elif not to and self.first_organiser:
            to = [self.first_organiser]
        guests = [item for item in trip.going if item.guest_name]
        local = trip.starts_at.astimezone(self.settings.zone)
        fields = {
            "trip_title": trip.title,
            "trip_time": " ".join([local.strftime("%A"), str(local.day), local.strftime("%B %Y at %H:%M")]),
            "free_places": max(trip.places - len(trip.going) - len(guests), 0),
            "waiting_count": len(trip.waiting),
            "signed": " and ".join(person.name for person in people) if people else self.settings.club_name,
        }
        return [self._slip(row.kind, address, to, fields) for address in to]

    def _slip(self, kind: str, to: str, back: list[str], fields: dict) -> dict:
        fields = {"club_name": self.settings.club_name, "signed": self.settings.club_name, "name": "",
                  **fields}
        subject, body = self.texts.lookup(kind, fields)
        return {"to": to, "subject": subject, "body": body, "kind": kind, "reply_to": back}

    def _cells(self, record: ClubRecord, trip: Trip | None, row: Entry) -> dict:
        if trip is None:
            return dict(row.details)
        booked = 0
        for item in trip.going:
            booked += 2 if item.guest_name else 1
        return {
            "trip_title": trip.title,
            "trip_time": format_row(trip.starts_at, self.settings.zone),
            "free_places": trip.places - booked if booked < trip.places else 0,
            "waiting_count": len(trip.waiting),
            "signed": self._footer_check(record, trip),
            **row.details,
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
