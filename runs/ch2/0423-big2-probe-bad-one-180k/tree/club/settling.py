"""Settling the costs of a trip: who shares them, what each person owes, and who pays whom.

`settle_trip` is what happens on `POST /trips/{id}/settle` and `figures_for` is what
`GET /trips/{id}/settlement` answers. Money is whole pence throughout.
"""

from __future__ import annotations

from datetime import datetime

from .audit import OWE, Entry
from .ledger import Ledger
from .records import ClubRecord, Member, Trip
from .refusals import Refusal
from .settings import ClubSettings


def split_equally(amount_pence: int, people: list[int]) -> list[int]:
    """Equal shares in whole pence that add up exactly. The odd pennies go one each to the first
    people in the list, which is the order they signed up."""
    if not people:
        return []
    each = amount_pence // len(people)
    odd = amount_pence - each * len(people)
    return [each + 1 if turn < odd else each for turn in range(len(people))]


def part_of(amount_pence: int, percent: float) -> int:
    """A percentage of an amount, to the nearest penny."""
    return int(amount_pence * percent / 100 + 0.5)


def show_amount(pence: int, symbol: str) -> str:
    """12.50 with the club's currency sign in front, for people to read."""
    pounds, rest = divmod(abs(pence), 100)
    return f"{'-' if pence < 0 else ''}{symbol}{pounds}.{rest:02d}"


# ----- who shares the costs -----------------------------------------------------------------------

def people_sharing(trip: Trip, ledger: Ledger, settings: ClubSettings) -> list[int]:
    """One entry per person: a member, then their guest, in the order they signed up. People who
    dropped out late come after everyone who went, if the club says that they still pay."""
    people: list[int] = []
    for booking in trip.going:
        people += [booking.member_id] * booking.seats
    if settings.late_dropout_pays:
        for drop in ledger.late_drops:
            if not trip.is_going(drop["member_id"]):
                people += [drop["member_id"]] * drop["heads"]
    return people


def may_see_costs(trip: Trip, ledger: Ledger, viewer: Member, settings: ClubSettings) -> bool:
    """Organisers, everyone who shares the costs, and whoever paid one of them."""
    if viewer.organiser:
        return True
    if viewer.id in people_sharing(trip, ledger, settings):
        return True
    return any(cost.paid_by == viewer.id for cost in ledger.costs)


# ----- the sums -----------------------------------------------------------------------------------

def balances_of(trip: Trip, ledger: Ledger, settings: ClubSettings) -> dict[int, int]:
    """What each person has paid less what they owe; above zero means they are owed money."""
    people = people_sharing(trip, ledger, settings)
    balances: dict[int, int] = {}
    for cost in ledger.costs:
        balances[cost.paid_by] = balances.get(cost.paid_by, 0) + cost.amount_pence
        for person, part in zip(people, split_equally(cost.amount_pence, people)):
            balances[person] = balances.get(person, 0) - part
    return balances


def fewest_payments(balances: list[dict]) -> list[dict]:
    """Payments that bring every balance to zero: the biggest debt pays the biggest credit first.

    `balances` is [{"member_id", "balance_pence"}]; returns [{"from", "to", "amount_pence"}].
    """
    left = {b["member_id"]: b["balance_pence"] for b in balances if b["balance_pence"]}
    payments = []
    while left:
        debtor = min(sorted(left), key=left.get)
        creditor = max(sorted(left), key=left.get)
        amount = min(-left[debtor], left[creditor])
        if amount <= 0:
            break
        payments.append({"from": debtor, "to": creditor, "amount_pence": amount})
        left[debtor] += amount
        left[creditor] -= amount
        left = {member_id: balance for member_id, balance in left.items() if balance}
    return payments


def _name(record: ClubRecord, member_id: int, viewer: Member | None) -> str:
    """Organisers read full names, everybody else "Mary O."."""
    member = record.member(member_id)
    if member is None:
        return "Former member"
    if viewer is None or viewer.organiser or viewer.id == member_id:
        return member.name
    return member.short_name


def work_out(record: ClubRecord, trip: Trip, ledger: Ledger, settings: ClubSettings) -> dict:
    """The figures of a settlement: the total, each person's share, and the payments."""
    people = people_sharing(trip, ledger, settings)
    owes = dict.fromkeys(people, 0)
    paid = dict.fromkeys(people, 0)
    for cost in ledger.costs:
        paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
        owes.setdefault(cost.paid_by, 0)
        for person, part in zip(people, split_equally(cost.amount_pence, people)):
            owes[person] += part
    shares = [{"member_id": member_id, "name": _name(record, member_id, None), "owes_pence": owes[member_id],
               "paid_pence": paid[member_id], "balance_pence": paid[member_id] - owes[member_id]}
              for member_id in sorted(owes)]
    payments = fewest_payments(shares)
    for payment in payments:
        payment["from_name"] = _name(record, payment["from"], None)
        payment["to_name"] = _name(record, payment["to"], None)
        payment["amount"] = show_amount(payment["amount_pence"], settings.currency_symbol)
    return {"total_pence": sum(cost.amount_pence for cost in ledger.costs), "shares": shares,
            "payments": payments}


def figures_for(record: ClubRecord, trip: Trip, viewer: Member, settings: ClubSettings) -> dict:
    """The settlement as this person may see it: a member gets their own side only."""
    ledger = record.ledgers.get(trip.id) or Ledger()
    if not may_see_costs(trip, ledger, viewer, settings):
        raise Refusal(403, "Only people who went on this trip can see its costs.", "not_on_trip")
    figures = ledger.settled or work_out(record, trip, ledger, settings)
    if viewer.organiser:
        return figures
    return {**figures,
            "shares": [share for share in figures["shares"] if share["member_id"] == viewer.id],
            "payments": [{**p, "from_name": _name(record, p["from"], viewer), "to_name": _name(record, p["to"], viewer)}
                         for p in figures["payments"] if viewer.id in (p["from"], p["to"])]}


# ----- settling -----------------------------------------------------------------------------------

def settle_trip(record: ClubRecord, trip: Trip, settings: ClubSettings, now: datetime) -> list[Entry]:
    """Freeze the figures and say who must be told what they owe. Settling twice changes nothing."""
    ledger = record.ledgers.setdefault(trip.id, Ledger())
    if ledger.settled is not None:
        return []
    if not trip.has_started(now):
        raise Refusal(409, "This trip has not started yet, so its accounts cannot be settled.",
                      "trip_not_started")
    ledger.settled = work_out(record, trip, ledger, settings)
    return [Entry(OWE, payment["from"], trip.id, {"amount": payment["amount"], "payee": payment["to_name"]})
            for payment in ledger.settled["payments"]]


def reopen_trip(record: ClubRecord, trip: Trip) -> bool:
    """Open the accounts again; the figures are worked out afresh from then on."""
    ledger = record.ledgers.get(trip.id)
    if ledger is None or ledger.settled is None:
        return False
    ledger.settled = None
    return True
