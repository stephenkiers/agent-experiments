"""Trip costs: what was spent, who shares it, what each person owes, and settling up.

Everyone who went shares each cost equally, a guest counting as one more head placed right after the
member who brought them (and paid for by them). Someone who dropped out in the late window still shares
(when `late_dropout_pays` is on). Costs stop changing once the trip is settled, until an organiser reopens it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from . import notices as tell
from .clock import write_time
from .money import money_text
from .notices import Notice
from .plans import Cost
from .records import ClubRecord, Member, Trip
from .refusals import Refusal


@dataclass
class Figures:
    total: int
    owes: dict[int, int] = field(default_factory=dict)
    paid: dict[int, int] = field(default_factory=dict)
    members: list[int] = field(default_factory=list)
    payments: list[dict] = field(default_factory=list)


def _display(record: ClubRecord, member_id: int, organiser: bool) -> str:
    """Organisers see full names; everyone else sees a first name and an initial (X3)."""
    member = record.member(member_id)
    if member is None:
        return "Former member"
    return member.name if organiser else member.short_name


def refuse_if_settled(trip: Trip) -> None:
    if trip.settled:
        raise Refusal(409, "The costs for this trip are settled, so they cannot be changed. "
                           "An organiser can reopen them.", "costs_settled")


def may_record(trip: Trip, member: Member) -> None:
    if not (member.organiser or trip.went(member.id)):
        raise Refusal(403, "Only people who went on the trip can record costs.", "not_on_trip")


def may_see(trip: Trip, member: Member) -> None:
    if not (member.organiser or trip.went(member.id)):
        raise Refusal(403, "Only people who went on the trip can see its costs.", "not_on_trip")


def may_change(trip: Trip, cost: Cost, member: Member) -> bool:
    """A member changes or deletes only the costs they paid (B5); an organiser changes any."""
    return member.organiser or (cost.paid_by == member.id and trip.went(member.id))


def find(trip: Trip, cost_id: int) -> Cost:
    cost = next((cost for cost in trip.costs if cost.id == cost_id), None)
    if cost is None:
        raise Refusal(404, "We could not find that cost.", "cost_not_found")
    return cost


def _as_dict(cost: Cost) -> dict:
    return cost.to_dict()


def _history(trip: Trip, now: datetime, by: Member, action: str, before, after) -> None:
    trip.cost_history.append({"at": write_time(now), "by": by.email, "action": action,
                              "before": before, "after": after})


def add(trip: Trip, now: datetime, by: Member, fields: dict) -> Cost:
    trip.cost_seq += 1
    cost = Cost(id=trip.cost_seq, description=fields["description"], amount_pence=fields["amount_pence"],
                paid_by=fields["paid_by"], added_by=by.id)
    trip.costs.append(cost)
    _history(trip, now, by, "added", None, _as_dict(cost))
    return cost


def change(trip: Trip, now: datetime, by: Member, cost: Cost, fields: dict) -> None:
    before = _as_dict(cost)
    for key, value in fields.items():
        setattr(cost, key, value)
    _history(trip, now, by, "changed", before, _as_dict(cost))


def delete(trip: Trip, now: datetime, by: Member, cost: Cost) -> None:
    trip.costs.remove(cost)
    _history(trip, now, by, "deleted", _as_dict(cost), None)


def costs_view(trip: Trip, record: ClubRecord, organiser: bool) -> dict:
    return {
        "total_pence": sum(cost.amount_pence for cost in trip.costs),
        "costs": [{"id": cost.id, "description": cost.description, "amount_pence": cost.amount_pence,
                   "paid_by": cost.paid_by, "paid_by_name": _display(record, cost.paid_by, organiser)}
                  for cost in trip.costs],
        "settled": trip.settled,
    }


def figures(trip: Trip, record: ClubRecord, split, plan) -> Figures:
    """Each person's share and payment, and the payments that square everyone up."""
    heads: list[int] = []
    sharers = sorted(trip.going + trip.late_dropouts, key=lambda booking: booking.order)
    for booking in sharers:
        heads.append(booking.member_id)
        if booking.guest_name:
            heads.append(booking.member_id)
    owes: dict[int, int] = {}
    paid: dict[int, int] = {}
    for cost in trip.costs:
        cost_heads = heads or [cost.paid_by]
        shares = split(cost.amount_pence, cost_heads)
        if len(shares) != len(cost_heads) or sum(shares) != cost.amount_pence:
            raise RuntimeError("The cost splitter did not divide a cost into shares that add up to it.")
        for member_id, share in zip(cost_heads, shares):
            owes[member_id] = owes.get(member_id, 0) + share
        paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
    members = sorted(set(owes) | set(paid))
    balances = [{"member_id": member_id, "balance_pence": paid.get(member_id, 0) - owes.get(member_id, 0)}
                for member_id in members]
    payments = plan([balance for balance in balances if balance["balance_pence"] != 0])
    return Figures(total=sum(cost.amount_pence for cost in trip.costs), owes=owes, paid=paid,
                   members=members, payments=payments)


def settlement_view(trip: Trip, record: ClubRecord, fig: Figures, viewer: Member) -> dict:
    """An organiser sees everything; anyone who went sees their own share and the payments they are in."""
    organiser = viewer.organiser
    shares = [{"member_id": member_id, "name": _display(record, member_id, organiser),
               "owes_pence": fig.owes.get(member_id, 0), "paid_pence": fig.paid.get(member_id, 0),
               "balance_pence": fig.paid.get(member_id, 0) - fig.owes.get(member_id, 0)}
              for member_id in fig.members if organiser or member_id == viewer.id]
    payments = [{"from": payment["from"], "to": payment["to"], "amount_pence": payment["amount_pence"],
                 "from_name": _display(record, payment["from"], organiser),
                 "to_name": _display(record, payment["to"], organiser)}
                for payment in fig.payments if organiser or viewer.id in (payment["from"], payment["to"])]
    return {"total_pence": fig.total, "shares": shares, "payments": payments, "settled": trip.settled}


def settle_notices(trip: Trip, record: ClubRecord, fig: Figures, symbol: str) -> list[Notice]:
    """One mail to each person who owes money, naming the total and the people to pay."""
    owed: dict[int, dict[int, int]] = {}
    for payment in fig.payments:
        to_each = owed.setdefault(payment["from"], {})
        to_each[payment["to"]] = to_each.get(payment["to"], 0) + payment["amount_pence"]
    notices = []
    for debtor in sorted(owed):
        # each payee by their own member number (two people with one name stay apart), with the amount
        payees = [f"{_display(record, payee, True)} {money_text(amount, symbol)}"
                  for payee, amount in owed[debtor].items()]
        total = sum(owed[debtor].values())
        notices.append(Notice(kind=tell.OWE, member_id=debtor, trip_id=trip.id,
                              details={"amount": money_text(total, symbol), "payee": _join(payees)}))
    return notices


def _join(names: list[str]) -> str:
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


def history_view(trip: Trip) -> dict:
    return {"history": list(trip.cost_history)}
