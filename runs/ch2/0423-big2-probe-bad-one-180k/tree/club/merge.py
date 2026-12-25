"""One person in the club twice: everything under the double becomes the keeper's."""

from __future__ import annotations

from . import audit
from .refusals import Refusal, bad_request, not_found


def routes(office):
    return [("POST", r"/members/(\d+)/merge",
             lambda caller, body, query, member_id: merge(office, caller, int(member_id), body))]


def merge(office, caller, double_id: int, body: dict) -> dict:
    with office._work() as book:
        organiser = office._organiser(book, caller)
        record = office.record
        double = record.member(double_id)
        if double is None or not double.active:
            raise not_found("member")
        into = body.get("into") if isinstance(body, dict) else None
        if into is None:
            raise bad_request("Please say which member to merge into.", "into_required")
        if isinstance(into, bool) or not isinstance(into, int):
            raise bad_request("`into` must be a member number.", "into_bad")
        if into == double_id:
            raise bad_request("A member cannot be merged into themselves.", "into_same")
        keeper = record.member(into)
        if keeper is None or not keeper.active:
            raise not_found("member")
        office._intend(book, organiser, "merged members", member=keeper)
        if organiser.id == double_id:
            raise Refusal(409, "You cannot merge away the member you are logged in as.", "merge_self")
        office._did(book, organiser, "merged members", member=keeper)
        first_row = len(book.rows)
        book.merging = True
        try:
            _merge(office, book, double, keeper)
        finally:
            book.merging = False
        ours = {double_id, keeper.id}
        book.rows[first_row:] = [row for row in book.rows[first_row:]
                                 if row.member_id not in ours and row.kind != audit.LEADER_GONE]
        return {}


def _swap(value, double_id: int, keeper_id: int):
    return keeper_id if value == double_id else value


def _dedupe(items: list) -> list:
    out = []
    for item in items:
        if item not in out:
            out.append(item)
    return out


def _move_key(table: dict, double_id: int, keeper_id: int) -> None:
    """The keeper's entry wins; otherwise the double's becomes theirs."""
    if double_id in table:
        value = table.pop(double_id)
        table.setdefault(keeper_id, value)


def _ids(items: list, double_id: int, keeper_id: int) -> list:
    return _dedupe([_swap(item, double_id, keeper_id) for item in items])


def _merge(office, book, double, keeper) -> None:
    record = office.record
    d, k = double.id, keeper.id
    for trip in record.trips.values():
        _merge_trip(book, trip, d, k)
    for plan in record.meal_plans.values():
        for meal in plan.meals:
            meal.cook = _swap(meal.cook, d, k)
            meal.shopper = _swap(meal.shopper, d, k)
            meal.skipped = _ids(meal.skipped, d, k)
        if plan.shopped is not None:
            plan.shopped.by = _swap(plan.shopped.by, d, k)
    from .polls import merge_polls
    merge_polls(record, d, k)
    if d in record.diets:
        diet = record.diets.pop(d)
        record.diets.setdefault(k, diet)
    for key in list(record.old_waiting_positions):
        trip_id, _, member_id = key.partition(":")
        if member_id == str(d):
            value = record.old_waiting_positions.pop(key)
            record.old_waiting_positions.setdefault(f"{trip_id}:{k}", value)
    for ledger in record.ledgers.values():
        _merge_ledger(ledger, d, k)
    if not keeper.phone and double.phone:
        keeper.phone = double.phone
    if keeper.timezone is None:
        keeper.timezone = double.timezone
    if keeper.known_as is None:
        keeper.known_as = double.known_as
    if keeper.second_email is None and double.second_email:
        keeper.second_email = double.second_email
    double.second_email = None
    keeper.away = keeper.away + [dict(one) for one in double.away if one not in keeper.away]
    double.away = []
    if keeper.emergency is None:
        keeper.emergency = double.emergency
    double.active = False   # as when somebody is removed, so they can still be forgotten later
    for table in (office.access.sessions, office.access.links):
        for token in [t for t, item in table.items() if item.get("member_id") == d]:
            del table[token]
    from .core import refresh_settled_names
    refresh_settled_names(record)


def _merge_trip(book, trip, d: int, k: int) -> None:
    one_each = _booking(trip, d), _booking(trip, k)
    if all(one_each):
        mine, theirs = one_each
        if mine in trip.going and theirs in trip.waiting:
            let_go = theirs   # the double is going, the keeper is waiting
        else:
            let_go = mine
        keep_id = k
        leader = trip.leader_id
        saved = {"answers": trip.answers.get(k), "register": trip.register.get(k),
                 "feedback": [dict(one) for one in trip.feedback if one["member_id"] == k]}
        owner = let_go.member_id
        book.detach(trip, let_go)
        _clear_trip_jobs(book, trip, owner)
        if owner == k:
            if saved["answers"] is not None:
                trip.answers[k] = saved["answers"]
            if saved["register"] is not None:
                trip.register[k] = saved["register"]
            trip.feedback[:] = [one for one in trip.feedback if one["member_id"] != d] + saved["feedback"]
        if leader in (d, k):
            trip.leader_id = keep_id
    trip.created_by = _swap(trip.created_by, d, k)
    trip.contacts = _ids(trip.contacts, d, k)
    trip.reminded = _ids(trip.reminded, d, k)
    trip.noted = _ids(trip.noted, d, k)
    trip.missing_sent = _ids(trip.missing_sent, d, k)
    trip.gifts = [{"giver": _swap(one["giver"], d, k), "to": _swap(one["to"], d, k)} for one in trip.gifts]
    trip.deposit_told = _ids(trip.deposit_told, d, k)
    trip.leader_id = _swap(trip.leader_id, d, k)
    for booking in trip.going + trip.waiting:
        booking.member_id = _swap(booking.member_id, d, k)
    if trip.offer is not None:
        trip.offer.holder = _swap(trip.offer.holder, d, k)
        if isinstance(trip.offer.sent_to, list):
            trip.offer.sent_to = _ids(trip.offer.sent_to, d, k)
    for table in (trip.kit_taken, trip.kit_back, trip.kept, trip.register, trip.deposits, trip.answers, trip.missing_asked):
        _move_key(table, d, k)
    for car in trip.cars:
        car["driver_id"] = _swap(car["driver_id"], d, k)
        seen = []
        for rider in car["riders"]:
            rider["member_id"] = _swap(rider["member_id"], d, k)
            if all(rider["member_id"] != other["member_id"] for other in seen):
                seen.append(rider)
        car["riders"][:] = seen
    for message in trip.messages:
        message["from_id"] = _swap(message["from_id"], d, k)
    for notice in trip.board:
        notice["from_id"] = _swap(notice["from_id"], d, k)
    trip.board_tell = _ids(trip.board_tell, d, k)
    keepers = any(one["member_id"] == k for one in trip.feedback)
    trip.feedback[:] = [one for one in trip.feedback if not (one["member_id"] == d and keepers)]
    for one in trip.feedback:
        one["member_id"] = _swap(one["member_id"], d, k)
    for duty in trip.duties:
        duty["done_by"] = _ids(duty["done_by"], d, k)
    hut = trip.hut
    if hut is not None:
        for table in (hut.assigned, hut.told, hut.requests, hut.pins):
            _move_key(table, d, k)
        hut.needs = _ids(hut.needs, d, k)
        hut.bedless = _ids(hut.bedless, d, k)
        hut.groups = [_ids(group, d, k) for group in hut.groups]


def _booking(trip, member_id: int):
    return next((item for item in trip.going + trip.waiting if item.member_id == member_id), None)


def _clear_trip_jobs(book, trip, owner: int) -> None:
    """What the person whose booking is let go had taken on the trip goes free."""
    for car in list(trip.cars):
        if car["driver_id"] == owner:
            trip.cars.remove(car)
        else:
            car["riders"][:] = [rider for rider in car["riders"] if rider["member_id"] != owner]
    plan = book.record.meal_plans.get(trip.id)
    if plan is not None:
        for meal in plan.meals:
            meal.cook = None if meal.cook == owner else meal.cook
            meal.shopper = None if meal.shopper == owner else meal.shopper
            meal.skipped = [m for m in meal.skipped if m != owner]
    hut = trip.hut
    if hut is not None:
        for table in (hut.assigned, hut.told, hut.requests, hut.pins):
            table.pop(owner, None)
        hut.needs = [m for m in hut.needs if m != owner]
        hut.bedless = [m for m in hut.bedless if m != owner]
        hut.groups = [[m for m in group if m != owner] for group in hut.groups]


def _merge_ledger(ledger, d: int, k: int) -> None:
    for cost in ledger.costs:
        cost.paid_by = _swap(cost.paid_by, d, k)
        cost.entered_by = _swap(cost.entered_by, d, k)
        if cost.split:
            total: dict[int, int] = {}
            for part in cost.split:
                member_id = _swap(part["member_id"], d, k)
                total[member_id] = total.get(member_id, 0) + part["percent"]
            cost.split = [{"member_id": m, "percent": p} for m, p in total.items()]
        if cost.shared_by:
            cost.shared_by = _ids(cost.shared_by, d, k)
    drops = []
    for drop in ledger.late_drops:
        if drop["member_id"] == d and any(one["member_id"] == k for one in ledger.late_drops):
            continue
        drop["member_id"] = _swap(drop["member_id"], d, k)
        if drop["member_id"] not in [one["member_id"] for one in drops]:
            drops.append(drop)
    ledger.late_drops[:] = drops
    figures = ledger.settled
    if figures is None:
        return
    shares = []
    for share in figures.get("shares", []):
        share["member_id"] = _swap(share["member_id"], d, k)
        same = next((one for one in shares if one["member_id"] == share["member_id"]), None)
        if same is None:
            shares.append(share)
            continue
        for key in ("owes_pence", "paid_pence", "balance_pence"):
            if key in share:
                same[key] = same.get(key, 0) + share[key]
        if "late_dropout" in share:
            same["late_dropout"] = bool(same.get("late_dropout")) or bool(share["late_dropout"])
    figures["shares"] = shares
    payments = []
    for line in figures.get("payments", []):
        line["from"], line["to"] = _swap(line["from"], d, k), _swap(line["to"], d, k)
        if line["from"] != line["to"]:
            payments.append(line)
    figures["payments"] = payments
    if "late_told" in figures:
        figures["late_told"] = _ids(figures["late_told"], d, k)
