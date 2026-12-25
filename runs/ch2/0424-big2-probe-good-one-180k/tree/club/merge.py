"""Two member records that are one person: everything kept under the double moves to the one who stays.

The caller (office) lets go of the double's booking where both are booked on a trip, and has the
due work free what was taken under it; this module then renames. It never sends mail itself.
"""

from __future__ import annotations

from . import poll_book as polls
from .membership import same_address
from .records import Booking, ClubRecord, Member, Trip


def _one(ids: list[int], old: int, new: int) -> list[int]:
    """The list with `old` named as `new`, each id once, in order of first appearance."""
    seen: list[int] = []
    for member_id in ids:
        member_id = new if member_id == old else member_id
        if member_id not in seen:
            seen.append(member_id)
    return seen


def _keyed(table: dict, old: int, new: int, join=None) -> None:
    """A dict keyed by member id: the double's entry goes to the one who stays, whose own entry wins."""
    if old not in table:
        return
    value = table.pop(old)
    if new not in table:
        table[new] = value
    elif join is not None:
        join(table[new], value)


def pick_to_let_go(trip: Trip, double: Member, keeper: Member) -> Booking | None:
    """On a trip where both are booked: the booking that goes. The going one stays; else the keeper's.
    The marks of the register (the keeper's first) are carried over to the booking that stays."""
    theirs, mine = trip.booking_of(double.id), trip.booking_of(keeper.id)
    if theirs is None or mine is None:
        return None
    gone, stays = (mine, theirs) if theirs in trip.going and mine not in trip.going else (theirs, mine)
    if mine.present is not None:
        stays.present = mine.present
        stays.guest_absent = mine.guest_absent
    elif stays.present is None and theirs.present is not None:
        stays.present = theirs.present
        stays.guest_absent = theirs.guest_absent
    return gone


def take_over_details(keeper: Member, double: Member, record: ClubRecord) -> None:
    if not keeper.phone and double.phone:
        keeper.phone = double.phone
    if keeper.timezone is None:
        keeper.timezone = double.timezone
    if keeper.known_as is None:
        keeper.known_as = double.known_as
    both = {(a["from"], a["to"]) for a in keeper.away + double.away}
    keeper.away = [{"from": first, "to": last} for first, last in sorted(both)]
    if keeper.emergency is None and double.emergency:
        keeper.emergency = dict(double.emergency)
    if keeper.id not in record.diets and double.id in record.diets:
        record.diets[keeper.id] = record.diets[double.id]
    record.diets.pop(double.id, None)


def clear_let_go_from_trip(trip: Trip, record: ClubRecord, member_id: int) -> None:
    """What the member held on a trip they are no longer booked on (roles; the rest is freed by due work)."""
    if trip.leader_id == member_id:
        trip.leader_id = None
    plan = record.meal_plans.get(trip.id)
    for meal in (plan.meals if plan else []):
        if meal.cook == member_id:
            meal.cook = None
        if meal.shopper == member_id:
            meal.shopper = None
    if trip.hut:
        hut = trip.hut
        for table in (hut.assigned, hut.told, hut.requests, hut.pins):
            table.pop(member_id, None)
        hut.needs = [m for m in hut.needs if m != member_id]
        hut.no_bed_told = [m for m in hut.no_bed_told if m != member_id]
        hut.groups = [[m for m in group if m != member_id] for group in hut.groups]


def rename_everywhere(record: ClubRecord, access, double: Member, keeper: Member) -> None:
    old, new = double.id, keeper.id
    for trip in record.trips.values():
        _rename_on_trip(trip, record, double, keeper)
    for key in [k for k in record.old_waiting_positions if k.endswith(f":{old}")]:
        place = record.old_waiting_positions.pop(key)
        record.old_waiting_positions.setdefault(f"{key[:-len(str(old))]}{new}", place)
    for plan in record.meal_plans.values():
        for meal in plan.meals:
            meal.cook = new if meal.cook == old else meal.cook
            meal.shopper = new if meal.shopper == old else meal.shopper
            meal.skipped = _one(meal.skipped, old, new)
        if plan.shopped and plan.shopped.by == old:
            plan.shopped.by = new
    for ledger in record.ledgers.values():
        _rename_in_ledger(ledger, double, keeper)
    for table in (access.links, access.sessions):
        for token in [t for t, entry in table.items() if entry.get("member_id") == old]:
            del table[token]
    polls.merge_into(record, old, new)
    for mail in record.mailbox:
        if mail["member_id"] == old:
            mail["member_id"] = new
    del record.members[old]
    record.merged_away.append(old)


def _rename_on_trip(trip: Trip, record: ClubRecord, double: Member, keeper: Member) -> None:
    old, new = double.id, keeper.id
    theirs = trip.booking_of(old)
    if theirs is not None:
        theirs.member_id = new
    trip.contacts = _one(trip.contacts, old, new)
    if trip.created_by == old:
        trip.created_by = new
    if trip.leader_id == old:
        trip.leader_id = new
    if trip.offer:
        if trip.offer.holder == old:
            trip.offer.holder = new
        trip.offer.sent_to = _one(trip.offer.sent_to, old, new)
    trip.reminded = _one(trip.reminded, old, new)
    trip.watchers = _one(trip.watchers, old, new)
    trip.note_sent = _one(trip.note_sent, old, new)
    trip.deposit_told = _one(trip.deposit_told, old, new)
    trip.missing_timed = _one(trip.missing_timed, old, new)
    asked = trip.missing_asked.pop(old, None)
    if asked is not None and asked > trip.missing_asked.get(new, ""):
        trip.missing_asked[new] = asked
    trip.board_tell = _one(trip.board_tell, old, new)
    for notice in trip.board:
        if notice["member_id"] == old:
            notice["member_id"] = new
    for message in trip.messages:
        if message["from_id"] == old:
            message["from_id"] = new
    for car in trip.cars:
        if car.driver_id == old:
            car.driver_id = new
        _fold_riders(car, old, new)
    _keyed(trip.answers, old, new, lambda kept, extra: [kept.setdefault(q, a) for q, a in extra.items()])
    for who in trip.kit_taken.values():
        _keyed(who, old, new)
    for held in (trip.kit_returned, trip.kit_lost):
        for who in held.values():
            _keyed(who, old, new)
    trip.kit_late_told = _one(trip.kit_late_told, old, new)
    _keyed(trip.kept, old, new)
    for duty in trip.duties:
        duty["done_by"] = _one(duty["done_by"], old, new)
    seen = [f for f in trip.feedback if f["member_id"] == new]
    trip.feedback = [f for f in trip.feedback if not (f["member_id"] == old and seen)]
    for entry in trip.feedback:
        if entry["member_id"] == old:
            entry["member_id"] = new
    if trip.hut:
        _rename_in_hut(trip.hut, double, keeper)


def _fold_riders(car, old: int, new: int) -> None:
    kept: list[dict] = []
    for rider in car.riders:
        member_id = new if rider["member_id"] == old else rider["member_id"]
        if member_id == car.driver_id:
            continue
        again = next((r for r in kept if r["member_id"] == member_id), None)
        if again is not None:
            continue
        kept.append({**rider, "member_id": member_id})
    car.riders = kept


def _rename_in_hut(hut, double: Member, keeper: Member) -> None:
    old, new = double.id, keeper.id
    for table in (hut.assigned, hut.told, hut.pins):
        _keyed(table, old, new)
    _keyed(hut.requests, old, new)
    for emails in hut.requests.values():
        for at, email in enumerate(emails):
            if same_address(email) == same_address(double.email):
                emails[at] = keeper.email
    hut.needs = _one(hut.needs, old, new)
    hut.no_bed_told = _one(hut.no_bed_told, old, new)
    hut.groups = [_one(group, old, new) for group in hut.groups]


def _rename_in_ledger(ledger, double: Member, keeper: Member) -> None:
    old, new = double.id, keeper.id
    for cost in ledger.costs:
        cost.paid_by = new if cost.paid_by == old else cost.paid_by
        cost.entered_by = new if cost.entered_by == old else cost.entered_by
        if cost.split is not None:
            parts: dict[int, int] = {}
            for part in cost.split:
                member_id = new if part["member_id"] == old else part["member_id"]
                parts[member_id] = parts.get(member_id, 0) + part["percent"]
            cost.split = [{"member_id": m, "percent": p} for m, p in parts.items()]
        if cost.shared_by is not None:
            cost.shared_by = _one(cost.shared_by, old, new)
    for drop in ledger.late_drops:
        if drop["member_id"] == old:
            drop["member_id"] = new
        drop["ahead"] = _one(drop.get("ahead", []), old, new)
    for deposit in ledger.deposits.values():
        if deposit["held_by"] == old:
            deposit["held_by"] = new
    _keyed(ledger.deposits, old, new)
    if ledger.settled is not None:
        _rename_in_settled(ledger.settled, double, keeper)


def _rename_in_settled(settled: dict, double: Member, keeper: Member) -> None:
    old, new = double.id, keeper.id
    shares: list[dict] = []
    for share in settled["shares"]:
        if share["member_id"] == old:
            share = {**share, "member_id": new, "name": keeper.name}
        again = next((s for s in shares if s["member_id"] == share["member_id"]), None)
        if again is None:
            shares.append(dict(share))
            continue
        for field in ("owes_pence", "paid_pence", "balance_pence"):
            again[field] += share[field]
        again["late_dropout"] = again.get("late_dropout", False) and share.get("late_dropout", False)
    settled["shares"] = sorted(shares, key=lambda s: s["member_id"])
    payments = []
    for payment in settled["payments"]:
        if {payment["from"], payment["to"]} == {old, new}:
            continue
        payment = dict(payment)
        for side in ("from", "to"):
            if payment[side] == old:
                payment[side] = new
                payment[f"{side}_name"] = keeper.name
        payments.append(payment)
    settled["payments"] = payments
    if "late_told" in settled:
        settled["late_told"] = _one(settled["late_told"], old, new)
