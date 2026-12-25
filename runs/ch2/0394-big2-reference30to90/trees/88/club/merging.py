"""Putting one member into another: the club then stands as if it had only ever known the one who stays.

`merge_members` rewrites everything the club keeps under the double so that it is kept under the one
who stays, lets go of the double's booking on a trip where both are booked and no longer wanted, and
removes the double from the club. It sends no mail to either of them.
"""

from __future__ import annotations

from . import notices as tell
from .access import AccessRecord
from .away import merged
from .membership import same_address
from .places import TripPlaces
from .polls import merge_polls
from .records import Booking, Member, Trip


def merge_members(places: TripPlaces, access: AccessRecord, double: Member, stay: Member) -> None:
    record = places.record
    d, s = double.id, stay.id
    first = len(places.notices)
    # Only so that the double can still be forgotten later: where they were written to.
    record.merged_away[d] = [a for a in [double.email, *double.former_emails, double.second_email] if a]

    # What the one who stays has not said, they take from the double.
    if not stay.phone.strip() and double.phone.strip():
        stay.phone = double.phone
    if stay.timezone is None:
        stay.timezone = double.timezone
    if not stay.known_as:
        stay.known_as = double.known_as
    if (not stay.second_email and double.second_email
            and same_address(double.second_email) != same_address(stay.email)):
        stay.second_email = double.second_email
    stay.away = merged(stay.away, double.away)
    if stay.emergency is None and double.emergency:
        stay.emergency = dict(double.emergency)
    if d in record.diets and s not in record.diets:
        record.diets[s] = record.diets[d]
    record.diets.pop(d, None)

    both_booked = {trip.id for trip in record.trips.values()
                   if trip.booking_of(d) is not None and trip.booking_of(s) is not None}
    for trip in record.trips.values():
        _merge_trip(places, trip, double, stay)
    for trip_id, plan in record.meal_plans.items():
        _merge_meals(plan, d, s, trip_id in both_booked)
    for ledger in record.ledgers.values():
        _merge_ledger(ledger, d, s, stay.shown_name)

    merge_polls(record, d, s)

    positions = record.old_waiting_positions
    for key in list(positions):
        trip_part, _, member_part = key.partition(":")
        if member_part == str(d):
            value = positions.pop(key)
            positions.setdefault(f"{trip_part}:{s}", value)

    # Nobody logs in as the double any more.
    access.sessions = {token: item for token, item in access.sessions.items() if item.get("member_id") != d}
    access.links = {token: item for token, item in access.links.items() if item.get("member_id") != d}
    for mail in record.mailbox:
        if mail["member_id"] == d:
            mail["member_id"] = s
    del record.members[d]

    # The merge itself is silent; others hear only what follows from a booking let go.
    sent = [n for n in places.notices[first:]
            if n.member_id not in (d, s) and n.kind != tell.DROPOUT_ALERT]
    for notice in sent:
        for key, value in list(notice.details.items()):
            if key.endswith("_id") and value == d:
                notice.details[key] = s
    places.notices[first:] = sent


def _ids(ids: list[int], d: int, s: int) -> list[int]:
    return list(dict.fromkeys(s if member_id == d else member_id for member_id in ids))


def _rekey(items: dict, d: int, s: int) -> dict:
    """The same dict with the double's entry the stay's; where both have one, the stay's."""
    if d not in items:
        return items
    result: dict = {}
    for key, value in items.items():
        new = s if key == d else key
        if new not in result or key == s:
            result[new] = value
    return result


def _choose(double_booking: Booking, stay_booking: Booking, going: list[Booking]) -> tuple[Booking, Booking]:
    """(the booking that stays, the one let go), with answers and marks of the stay's counting."""
    if double_booking in going and stay_booking not in going:
        keeper, loser = double_booking, stay_booking
    else:
        keeper, loser = stay_booking, double_booking
    keeper.answers = {**double_booking.answers, **stay_booking.answers}
    keeper.present = stay_booking.present if stay_booking.present is not None else double_booking.present
    return keeper, loser


def _merge_trip(places: TripPlaces, trip: Trip, double: Member, stay: Member) -> None:
    d, s = double.id, stay.id
    both = trip.booking_of(d) is not None and trip.booking_of(s) is not None
    if both:
        keeper, loser = _choose(trip.booking_of(d), trip.booking_of(s), trip.going)
        if trip.leader_id == d and keeper in trip.going:
            trip.leader_id = s
        places.release_booking(trip, loser)
    if trip.booked_at_cancel is not None:
        going, waiting = trip.booked_at_cancel
        found = {b.member_id: b for b in going + waiting if b.member_id in (d, s)}
        if len(found) == 2:
            _, loser = _choose(found[d], found[s], going)
            (going if loser in going else waiting).remove(loser)
        for booking in going + waiting:
            if booking.member_id == d:
                booking.member_id = s
    for booking in trip.going + trip.waiting:
        if booking.member_id == d:
            booking.member_id = s

    trip.created_by = s if trip.created_by == d else trip.created_by
    trip.contacts = _ids(trip.contacts, d, s)
    trip.leader_id = s if trip.leader_id == d else trip.leader_id
    trip.reminded = _ids(trip.reminded, d, s)
    trip.reminded_due = _rekey(trip.reminded_due, d, s)
    trip.joining_noted = _ids(trip.joining_noted, d, s)
    trip.kept = _rekey(trip.kept, d, s)
    trip.missing_noted = _ids(trip.missing_noted, d, s)
    trip.kit_late_told = _ids(trip.kit_late_told, d, s)
    trip.missing_asked = _rekey(trip.missing_asked, d, s)
    trip.deposit_told = _ids(trip.deposit_told, d, s)
    trip.watchers = _ids(trip.watchers, d, s)
    seen: set[int] = set()
    for give in trip.gives:
        give.giver, give.to = (s if give.giver == d else give.giver), (s if give.to == d else give.to)
    trip.gives = [give for give in trip.gives
                  if give.giver != give.to and not (give.giver in seen or seen.add(give.giver))]
    if trip.offer is not None:
        if trip.offer.holder == d:
            trip.offer.holder = s
        trip.offer.sent_to = _ids(trip.offer.sent_to, d, s)
    for item in trip.board:
        if item.writer_id == d:
            item.writer_id = s
    trip.board_tell = list(dict.fromkeys(_ids(trip.board_tell, d, s)))
    for message in trip.messages:
        if message.from_id == d:
            message.from_id = s
    if any(item.member_id == s for item in trip.feedback):  # the stay's counts
        trip.feedback = [item for item in trip.feedback if item.member_id != d]
    for item in trip.feedback:
        if item.member_id == d:
            item.member_id = s
    for item in trip.kit:
        item.taken = _rekey(item.taken, d, s)
        item.returned = _rekey(item.returned, d, s)
        item.lost = _rekey(item.lost, d, s)
    if trip.kit_at_cancel is not None:
        trip.kit_at_cancel = {key: _rekey(taken, d, s) for key, taken in trip.kit_at_cancel.items()}
    trip.freed_at_cancel = _ids(trip.freed_at_cancel, d, s)
    for duty in trip.duties:
        duty.done_by = _ids(duty.done_by, d, s)
    for car in trip.cars:
        car.driver_id = s if car.driver_id == d else car.driver_id
        car.riders = _rekey(car.riders, d, s)
    if trip.hut is not None:
        _merge_hut(trip.hut, double, stay)


def _merge_hut(hut, double: Member, stay: Member) -> None:
    d, s = double.id, stay.id
    hut.assigned = _rekey(hut.assigned, d, s)
    hut.told = _rekey(hut.told, d, s)
    hut.pins = _rekey(hut.pins, d, s)
    hut.requests = _rekey(hut.requests, d, s)
    old, new = same_address(double.email), same_address(stay.email)
    for asker_id, wanted in list(hut.requests.items()):
        own = new if asker_id == s else None
        moved = dict.fromkeys(stay.email if same_address(a) == old else a for a in wanted)
        hut.requests[asker_id] = [a for a in moved if same_address(a) != own]
    hut.needs = _ids(hut.needs, d, s)
    hut.no_bed_told = _ids(hut.no_bed_told, d, s)
    groups = []
    for group in hut.groups:
        merged = _ids(group, d, s)
        if len(merged) < 2 and len(group) >= 2:
            continue
        groups.append(merged)
    hut.groups = groups


def _merge_meals(plan, d: int, s: int, both_booked: bool) -> None:
    for meal in plan.meals:
        meal.cook = s if meal.cook == d else meal.cook
        meal.shopper = s if meal.shopper == d else meal.shopper
        if both_booked:
            meal.skipped = [member_id for member_id in meal.skipped if member_id != d]
        else:
            meal.skipped = _ids(meal.skipped, d, s)
    if plan.shopped is not None and plan.shopped.by == d:
        plan.shopped.by = s


def _merge_ledger(ledger, d: int, s: int, stay_name: str) -> None:
    for cost in ledger.costs:
        cost.paid_by = s if cost.paid_by == d else cost.paid_by
        cost.entered_by = s if cost.entered_by == d else cost.entered_by
        if cost.split is not None:
            cost.split = _merge_split(cost.split, d, s)
        if cost.shared_by is not None:
            cost.shared_by = _ids(cost.shared_by, d, s)
    for entry in ledger.log:  # the figures an entry saw are about people, so they follow
        for side in ("before", "after"):
            seen = entry.get(side)
            if isinstance(seen, dict):
                if seen.get("paid_by") == d:
                    seen["paid_by"] = s
                if isinstance(seen.get("split"), list):
                    seen["split"] = _merge_split(seen["split"], d, s)
                if isinstance(seen.get("shared_by"), list):
                    seen["shared_by"] = _ids(seen["shared_by"], d, s)
    drops = []
    for drop in ledger.late_drops:
        if drop["member_id"] == d and any(other["member_id"] == s for other in ledger.late_drops):
            continue
        drop["member_id"] = s if drop["member_id"] == d else drop["member_id"]
        drop["ahead"] = [m for m in _ids(drop.get("ahead", []), d, s) if m != drop["member_id"]]
        drops.append(drop)
    ledger.late_drops = drops
    if d in ledger.deposits and s in ledger.deposits:
        del ledger.deposits[d]
    ledger.deposits = _rekey(ledger.deposits, d, s)
    for deposit in ledger.deposits.values():
        if deposit["held_by"] == d:
            deposit["held_by"] = s
    if ledger.settled is not None:
        _merge_settled(ledger.settled, d, s, stay_name)


def _merge_split(split: list[dict], d: int, s: int) -> list[dict]:
    result: list[dict] = []
    for part in split:
        member_id = s if part["member_id"] == d else part["member_id"]
        same = next((p for p in result if p["member_id"] == member_id), None)
        if same is None:
            result.append({"member_id": member_id, "percent": part["percent"]})
        else:
            same["percent"] += part["percent"]
    return result


def _merge_settled(settled: dict, d: int, s: int, stay_name: str) -> None:
    shares: list[dict] = []
    for share in settled["shares"]:
        if share["member_id"] == d:
            share = {**share, "member_id": s, "name": stay_name}
        same = next((p for p in shares if p["member_id"] == s), None) if share["member_id"] == s else None
        if same is None:
            shares.append(dict(share))
            continue
        for key in ("owes_pence", "paid_pence", "balance_pence"):
            if key in share or key in same:
                same[key] = same.get(key, 0) + share.get(key, 0)
    settled["shares"] = shares
    payments = []
    for payment in settled["payments"]:
        if {payment["from"], payment["to"]} == {d, s}:
            continue
        moved = {**payment, "from": s if payment["from"] == d else payment["from"],
                 "to": s if payment["to"] == d else payment["to"]}
        if payment["from"] == d and "from_name" in moved:
            moved["from_name"] = stay_name
        if payment["to"] == d and "to_name" in moved:
            moved["to_name"] = stay_name
        payments.append(moved)
    settled["payments"] = payments
    if "late_told" in settled:
        settled["late_told"] = _ids(settled["late_told"], d, s)
