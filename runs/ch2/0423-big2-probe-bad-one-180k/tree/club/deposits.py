"""Deposits: money paid up front to a member who holds it, and counted when the costs are settled."""

from __future__ import annotations

from .clock import date_for
from .records import Trip
from .refusals import Refusal, bad_request, not_found


def moves(trip: Trip) -> dict[int, int]:
    """How much each member's `paid_pence` changes: the payer's goes up, the holder's down."""
    out: dict[int, int] = {}
    for payer, record in trip.deposits.items():
        holder = record["held_by"]
        if holder == payer:
            continue
        out[payer] = out.get(payer, 0) + record["amount_pence"]
        out[holder] = out.get(holder, 0) - record["amount_pence"]
    return out


def missing(trip: Trip, member_id: int) -> int:
    """What is still short of a going member's deposit; 0 for anyone else or with no deposit."""
    return max(0, _due(trip, member_id) - trip.deposits.get(member_id, {}).get("amount_pence", 0))


def is_late(trip: Trip, member, now, zone) -> bool:
    """The last day is over where this member is, they are going, and something is missing."""
    return bool(trip.deposit_by) and date_for(member, now, zone).isoformat() > trip.deposit_by \
        and missing(trip, member.id) > 0


def involved(trip: Trip, member_id: int) -> bool:
    return any(member_id == payer or member_id == record["held_by"] for payer, record in trip.deposits.items())


def routes(office):
    return [
        ("POST", r"/trips/(\d+)/deposits", lambda caller, body, query, trip_id: record(office, caller, trip_id, body)),
        ("DELETE", r"/trips/(\d+)/deposits/(\d+)",
         lambda caller, body, query, trip_id, member_id: remove(office, caller, trip_id, int(member_id))),
        ("GET", r"/trips/(\d+)/deposits", lambda caller, body, query, trip_id: report(office, caller, trip_id)),
    ]


def _member_id(office, body: dict, key: str) -> int:
    value = body.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise bad_request(f"Please give {key} as a member number.", f"{key}_bad")
    person = office.record.member(value)
    if person is None or not person.active:
        raise bad_request(f"{key} must be a member of the club.", f"{key}_bad")
    return value


def record(office, caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        organiser = office._organiser(book, caller)
        trip = office._trip(trip_id)
        member_id = _member_id(office, body, "member_id")
        holder = _member_id(office, body, "held_by")
        money = office._timetable(book)._money(body, False)
        office._intend(book, organiser, "recorded a deposit", member=office.record.member(member_id), trip=trip)
        sheet = office.record.ledgers.get(trip.id)
        if sheet is not None and sheet.settled is not None:
            raise Refusal(409, "The accounts for this trip are settled, so deposits can no longer change.",
                          "accounts_settled")
        found = trip.lookup(member_id)
        if found is None:
            raise Refusal(409, "Only someone going or waiting for the trip can pay a deposit.", "not_booked")
        if money is not None:
            amount = money["amount_pence"]
        elif trip.deposit_pence is None:
            raise Refusal(409, "This trip has no deposit, so please give the amount.", "no_deposit")
        else:
            amount = trip.deposit_pence * found.weight
        trip.deposits[member_id] = {"amount_pence": amount, "held_by": holder}
        office._did(book, organiser, "recorded a deposit", member=office.record.member(member_id), trip=trip)
        return {"amount_pence": amount}


def remove(office, caller, trip_id: int, member_id: int) -> dict:
    with office._work() as book:
        organiser = office._organiser(book, caller)
        trip = office._trip(trip_id)
        office._intend(book, organiser, "took away a deposit", member=office.record.member(member_id), trip=trip)
        sheet = office.record.ledgers.get(trip.id)
        if sheet is not None and sheet.settled is not None:
            raise Refusal(409, "The accounts for this trip are settled, so deposits can no longer change.",
                          "accounts_settled")
        if member_id not in trip.deposits:
            raise not_found("deposit")
        del trip.deposits[member_id]
        office._did(book, organiser, "took away a deposit", member=office.record.member(member_id), trip=trip)
        return {}


def _due(trip: Trip, member_id: int) -> int:
    found = next((item for item in trip.going if item.member_id == member_id), None)
    if found is None or trip.deposit_pence is None:
        return 0
    return trip.deposit_pence * found.weight


def report(office, caller, trip_id: int) -> dict:
    with office._work() as book:
        viewer = office._who(book, caller)
        trip = office._trip(trip_id)
        if not viewer.organiser:
            if not trip.is_going(viewer.id) and viewer.id not in trip.deposits:
                raise Refusal(403, "Only organisers and people going on the trip can see its deposits.", "not_on_trip")
            return {"due_pence": _due(trip, viewer.id),
                    "paid_pence": trip.deposits.get(viewer.id, {}).get("amount_pence", 0),
                    "deposit_by": trip.deposit_by,
                    "late": is_late(trip, viewer, book.now, office.settings.zone)}
        order = [item.member_id for item in trip.going]
        order += sorted(member_id for member_id in trip.deposits if member_id not in order)
        rows = []
        for member_id in order:
            person = office.record.member(member_id)
            have = trip.deposits.get(member_id)
            rows.append({"member_id": member_id, "name": person.name if person else "Former member",
                         "due_pence": _due(trip, member_id),
                         "paid_pence": have["amount_pence"] if have else 0,
                         "held_by": have["held_by"] if have else None,
                         "late": bool(person) and is_late(trip, person, book.now, office.settings.zone)})
        return {"deposits": rows}
