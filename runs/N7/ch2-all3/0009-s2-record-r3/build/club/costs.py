"""Trip costs, and who owes whom (B1–B13).

- A person on the trip records a cost only as the payer; an organiser may record for anyone (B5).
  They change or delete only what they recorded; an organiser may change anything (B5).
- A cost is shared by the people who went, a guest counting as one more head placed right after the
  member who brought them (B1). Someone who dropped out inside the late window still shares, with
  their guest, if `late_dropout_pays` is set (B2). Sign-up order decides who carries the odd pennies (B3).
- A person who went sees the costs and the total, but of the settlement only their own share and the
  payments they are part of (B6). Organisers see all.
- Every add, change and delete is kept for organisers, with the figures before and after (B10).
- Settling is an organiser's act, once the trip has started. It freezes the costs and mails each person
  who owes, once per payment. Settling again does nothing; reopening unfreezes (B11).
- How a cost is divided and who pays whom are separate, swappable parts (`shares.py`, `payments.py`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from . import checks
from . import notices as tell
from .clock import write_time
from .notices import Notice
from .records import Booking, ClubRecord, Cost, Member, Trip
from .refusals import Refusal, bad_request, not_found
from .settings import ClubSettings


@dataclass
class Costing:
    """The two swappable parts: `split(amount_pence, member_ids)` and `plan(balances)`."""

    split: Callable[[int, list[int]], list[int]]
    plan: Callable[[list[dict]], list[dict]]


# ----- who went -------------------------------------------------------------------------------------


def sharers(trip: Trip, settings: ClubSettings) -> list[Booking]:
    """The bookings that share the costs, in sign-up order: going, plus late drop-outs who pay."""
    people = {booking.member_id: booking for booking in trip.going}
    if settings.late_dropout_pays:
        for leaver in trip.late_leavers:
            people.setdefault(leaver.member_id, leaver)
    return sorted(people.values(), key=lambda booking: booking.seq)


def went(trip: Trip, settings: ClubSettings) -> set[int]:
    return {booking.member_id for booking in sharers(trip, settings)}


def on_trip(trip: Trip, settings: ClubSettings, member_id: int) -> bool:
    """Going, or a late drop-out who still pays: the same test as `went`. A waiting member is not on the trip."""
    return member_id in went(trip, settings)


def heads(people: list[Booking]) -> list[int]:
    """One entry per head: a member, then their guest right after them."""
    listed = []
    for booking in people:
        listed.append(booking.member_id)
        if booking.guest_name:
            listed.append(booking.member_id)
    return listed


# ----- the settlement -------------------------------------------------------------------------------


def settlement(trip: Trip, record: ClubRecord, settings: ClubSettings, costing: Costing) -> dict:
    """Everyone's share, balance and the payments that clear them, for the whole trip."""
    who_shares = heads(sharers(trip, settings))
    owes: dict[int, int] = {}
    paid: dict[int, int] = {}
    for cost in trip.costs:
        dividing = who_shares or [cost.paid_by]  # nobody went: the payer carries it alone
        portions = costing.split(cost.amount_pence, dividing)
        if len(portions) != len(dividing) or sum(portions) != cost.amount_pence:
            raise RuntimeError("The cost splitter did not divide a cost into the right shares.")
        for member_id, portion in zip(dividing, portions):
            owes[member_id] = owes.get(member_id, 0) + portion
        paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
    members = sorted(member for member in set(owes) | set(paid) if owes.get(member, 0) or paid.get(member, 0))
    shares = [{"member_id": member, "owes_pence": owes.get(member, 0), "paid_pence": paid.get(member, 0),
               "balance_pence": paid.get(member, 0) - owes.get(member, 0)} for member in members]
    payments = costing.plan([{"member_id": share["member_id"], "balance_pence": share["balance_pence"]}
                             for share in shares])
    return {"total_pence": sum(cost.amount_pence for cost in trip.costs), "shares": shares, "payments": payments}


def settlement_view(trip: Trip, record: ClubRecord, viewer: Member, settings: ClubSettings, costing: Costing) -> dict:
    _may_see(trip, viewer, settings)
    full = settlement(trip, record, settings, costing)
    shares = full["shares"]
    payments = full["payments"]
    if not viewer.organiser:
        shares = [share for share in shares if share["member_id"] == viewer.id]
        payments = [payment for payment in payments if viewer.id in (payment["from"], payment["to"])]
    return {
        "total_pence": full["total_pence"], "settled": trip.settled, "shares": shares,
        "payments": [{"from": payment["from"], "to": payment["to"], "amount_pence": payment["amount_pence"],
                      "from_name": _name(record, payment["from"], viewer),
                      "to_name": _name(record, payment["to"], viewer)} for payment in payments],
    }


def costs_view(trip: Trip, record: ClubRecord, viewer: Member, settings: ClubSettings) -> dict:
    _may_see(trip, viewer, settings)
    return {
        "total_pence": sum(cost.amount_pence for cost in trip.costs), "settled": trip.settled,
        "costs": [{"id": cost.id, "description": cost.description, "amount_pence": cost.amount_pence,
                   "paid_by": cost.paid_by, "paid_by_name": _name(record, cost.paid_by, viewer)}
                  for cost in trip.costs],
    }


def settle(places, trip: Trip, costing: Costing) -> list[Notice]:
    """Freeze the costs and mail each person who owes, once per payment. Nothing happens if already settled."""
    if places.now < trip.starts_at:
        raise Refusal(409, "The trip has not started yet, so its costs cannot be settled.", "not_started")
    if trip.settled:
        return []
    result = settlement(trip, places.record, places.settings, costing)  # worked out first, so a failure changes nothing
    trip.settled = True
    trip.settled_at = places.now
    symbol = places.settings.currency_symbol
    by_payer: dict[int, list[dict]] = {}
    for payment in result["payments"]:
        by_payer.setdefault(payment["from"], []).append(payment)
    notices = []
    for payer_id, payments in by_payer.items():  # one mail to each person who owes, naming every payee (B11)
        names, lines = [], []
        for payment in payments:
            payee = places.record.member(payment["to"])
            name = payee.name if payee else "the club"
            names.append(name)
            lines.append(f"{pounds(payment['amount_pence'], symbol)} to {name}")
        notices.append(Notice(tell.OWE, member_id=payer_id, trip_id=trip.id,
                              details={"payee": _join_names(names), "amount": "\n".join(lines)}))
    return notices


def _join_names(names: list[str]) -> str:
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


def reopen(trip: Trip) -> None:
    trip.settled = False
    trip.settled_at = None


def pounds(pence: int, symbol: str) -> str:
    return f"{symbol}{pence // 100}.{pence % 100:02d}"


# ----- recording costs ---------------------------------------------------------------------------------


def add_cost(places, trip: Trip, viewer: Member, body: dict) -> Cost:
    _refuse_if_settled(trip)
    _may_record(trip, viewer, places.settings)
    fields = _cost_fields(body, viewer, places.record, creating=True)
    cost = Cost(id=trip.next_cost_id(), description=fields["description"], amount_pence=fields["amount_pence"],
                paid_by=fields["paid_by"], recorded_by=viewer.id)
    trip.costs.append(cost)
    trip.cost_log.append(_entry("added", viewer, places.now, cost.id, None, _figures(cost)))
    return cost


def change_cost(places, trip: Trip, viewer: Member, cost_id: int, body: dict) -> Cost:
    _refuse_if_settled(trip)
    cost = _cost(trip, cost_id)
    _may_record(trip, viewer, places.settings)
    _own_or_organiser(cost, viewer)
    fields = _cost_fields(body, viewer, places.record, creating=False)
    if not fields:
        raise bad_request("Nothing to change: give a description, an amount or who paid.", "nothing_to_change")
    before = _figures(cost)
    for key, value in fields.items():
        setattr(cost, key, value)
    trip.cost_log.append(_entry("changed", viewer, places.now, cost.id, before, _figures(cost)))
    return cost


def remove_cost(places, trip: Trip, viewer: Member, cost_id: int) -> None:
    _refuse_if_settled(trip)
    cost = _cost(trip, cost_id)
    _may_record(trip, viewer, places.settings)
    _own_or_organiser(cost, viewer)
    trip.costs.remove(cost)
    trip.cost_log.append(_entry("deleted", viewer, places.now, cost.id, _figures(cost), None))


def cost_log(trip: Trip, viewer: Member) -> dict:
    if not viewer.organiser:
        raise Refusal(403, "Only an organiser can read the record of costs.", "organiser_only")
    return {"log": list(trip.cost_log)}


# ----- helpers ----------------------------------------------------------------------------------------


def _cost_fields(body: dict, viewer: Member, record: ClubRecord, creating: bool) -> dict:
    fields: dict = {}
    if creating or "description" in body:
        description = checks.text(body, "description", "description", required=creating)
        if description is not None:
            if not description:
                raise bad_request("Please say what the cost was for.", "description_required")
            fields["description"] = " ".join(description.split())
    if creating or "amount" in body:
        pence = checks.money(body, "amount", "amount", required=creating)
        if pence is not None:
            if pence <= 0:
                raise bad_request("The amount must be more than zero.", "amount_not_positive")
            fields["amount_pence"] = pence
    if body.get("paid_by") is not None:
        payer_id = checks.member_number(body, "paid_by", "person who paid")
        if not viewer.organiser and payer_id != viewer.id:
            raise Refusal(403, "You can only record a cost you paid yourself.", "not_your_payment")
        payer = record.member(payer_id)
        if payer is None or not payer.active:
            raise bad_request("We could not find who paid.", "payer_not_found")
        fields["paid_by"] = payer_id
    elif creating:
        fields["paid_by"] = viewer.id  # leaving out who paid means the person recording it
    return fields


def _may_record(trip: Trip, viewer: Member, settings: ClubSettings) -> None:
    if not viewer.organiser and not on_trip(trip, settings, viewer.id):
        raise Refusal(403, "Only people on the trip can record or change its costs.", "not_on_trip")


def _may_see(trip: Trip, viewer: Member, settings: ClubSettings) -> None:
    if not viewer.organiser and viewer.id not in went(trip, settings):
        raise Refusal(403, "Only people who went on the trip can see its costs.", "did_not_go")


def _own_or_organiser(cost: Cost, viewer: Member) -> None:
    """A member changes or deletes only a cost they paid (B5); an organiser may change any."""
    if not viewer.organiser and cost.paid_by != viewer.id:
        raise Refusal(403, "You can only change or delete a cost you paid yourself.", "not_your_cost")


def _refuse_if_settled(trip: Trip) -> None:
    if trip.settled:
        raise Refusal(409, "The costs of this trip are settled, so they are frozen until an organiser reopens them.",
                      "costs_settled")


def _cost(trip: Trip, cost_id: int) -> Cost:
    for cost in trip.costs:
        if cost.id == cost_id:
            return cost
    raise not_found("cost")


def _figures(cost: Cost) -> dict:
    return {"description": cost.description, "amount_pence": cost.amount_pence, "paid_by": cost.paid_by}


def _entry(action: str, viewer: Member, now, cost_id: int, before: dict | None, after: dict | None) -> dict:
    return {"action": action, "by": viewer.email, "at": write_time(now), "cost_id": cost_id,
            "before": before, "after": after}


def _name(record: ClubRecord, member_id: int, viewer: Member) -> str:
    """Full names for organisers, first name and an initial for everyone else (X3)."""
    member = record.member(member_id)
    if member is None:
        return "Former member"
    return member.name if viewer.organiser else member.short_name
