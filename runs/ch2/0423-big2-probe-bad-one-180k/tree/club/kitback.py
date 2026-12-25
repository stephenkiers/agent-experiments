"""Did the kit come back? What each person took, brought back or lost, and asking for what is still out."""

from __future__ import annotations

from datetime import datetime, time, timedelta

from . import audit
from .audit import Entry
from .clock import trip_date
from .refusals import Refusal, bad_request, not_found, organisers_only
from .records import Trip


def routes(office):
    return [
        ("POST", r"/trips/(\d+)/kit/returned",
         lambda caller, body, query, trip_id: returned(office, caller, int(trip_id), body)),
        ("POST", r"/trips/(\d+)/kit/lost",
         lambda caller, body, query, trip_id: lost(office, caller, int(trip_id), body)),
        ("GET", r"/kit/out", lambda caller, body, query: out(office, caller)),
    ]


def _whole(value: object, least: int) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= least


def _read(office, trip, body: dict, least: int):
    """The member, the item and the count a request names; 400 for a bad shape, 404 for what does not exist."""
    body = body if isinstance(body, dict) else {}
    member_id, name, count = body.get("member_id"), body.get("name"), body.get("count")
    if isinstance(member_id, bool) or not isinstance(member_id, int):
        raise bad_request("Please give the member number of the person.", "member_id_bad")
    if not isinstance(name, str) or not name.strip():
        raise bad_request("Please give the name of the kit.", "kit_name_required")
    if not _whole(count, least):
        raise bad_request(f"The count must be a whole number of {least} or more.", "kit_count_bad")
    return body, member_id, name, count


def _find(office, trip, member_id: int, name: str):
    member = office.record.member(member_id)
    if member is None:
        raise not_found("member")
    key = Trip.kit_key(name)
    item = next((one for one in trip.kit if Trip.kit_key(one["name"]) == key), None)
    if item is None:
        raise not_found("kit")
    return member, item, key


def _refuse_if_not_now(trip, now) -> None:
    if trip.cancelled:
        raise Refusal(409, "This trip has been cancelled, so no kit is out.", "trip_cancelled")
    if not trip.has_started(now):
        raise Refusal(409, "This trip has not started yet, so no kit is out.", "trip_not_started")


def _room(trip, member_id: int, key: str, returned: int, lost: int) -> bool:
    return returned + lost <= trip.kit_taken.get(member_id, {}).get(key, 0)


def returned(office, caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        who = office._who(book, caller)
        trip = office._trip(trip_id)
        if not who.organiser and trip.leader_id != who.id:
            raise organisers_only()
        body, member_id, name, count = _read(office, trip, body, 0)
        member, item, key = _find(office, trip, member_id, name)
        office._intend(book, who, "marked kit as brought back", member=member, trip=trip)
        _refuse_if_not_now(trip, book.now)
        if not _room(trip, member.id, key, count, trip.kit_lost(member.id, key)):
            raise Refusal(409, "That is more than this person has of that kit.", "kit_more_than_taken")
        have = trip.kit_returned(member.id, key)
        if count != have:
            mine = trip.kit_back.setdefault(member.id, {}).setdefault(key, {"returned": 0, "lost": 0})
            mine["returned"] = count
            office._did(book, who, "marked kit as brought back", member=member, trip=trip)
        return {}


def lost(office, caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        who = office._organiser(book, caller)
        trip = office._trip(trip_id)
        body, member_id, name, count = _read(office, trip, body, 1)
        timetable = office._timetable(book)
        if "price" not in body:
            raise bad_request("Please give the price of one.", "price_bad")
        try:
            price = timetable._money({"amount": body["price"]}, required=True)["amount_pence"]
        except Refusal:
            raise bad_request("The price must be an amount of money of more than nothing.", "price_bad")
        paid_by = body.get("paid_by")
        payer = None if isinstance(paid_by, bool) or not isinstance(paid_by, int) else office.record.member(paid_by)
        if payer is None or not payer.active:
            raise bad_request("Please give the member number of the person who paid.", "paid_by_bad")
        member, item, key = _find(office, trip, member_id, name)
        office._intend(book, who, "marked kit as lost", member=member, trip=trip)
        _refuse_if_not_now(trip, book.now)
        ledger = office.record.ledgers.get(trip.id)
        if ledger is not None and ledger.settled is not None:
            raise Refusal(409, "The accounts for this trip are settled, so the costs can no longer be changed.",
                          "accounts_settled")
        if not _room(trip, member.id, key, trip.kit_returned(member.id, key), trip.kit_lost(member.id, key) + count):
            raise Refusal(409, "That is more than this person has of that kit.", "kit_more_than_taken")
        cost_id = timetable.lost_slot(trip, who, item["name"], price * count, payer.id, member.id)
        mine = trip.kit_back.setdefault(member.id, {}).setdefault(key, {"returned": 0, "lost": 0})
        mine["lost"] += count
        office._did(book, who, "marked kit as lost", member=member, trip=trip)
        return {"cost_id": cost_id}


def out(office, caller) -> dict:
    with office._work() as book:
        office._organiser(book, caller)
        rows = []
        for trip in sorted(office.record.trips.values(), key=lambda one: (one.starts_at, one.id)):
            for booking in trip.going:
                member = office.record.member(booking.member_id)
                for item in trip.kit:
                    left = trip.kit_out(booking.member_id, Trip.kit_key(item["name"]), book.now)
                    if left:
                        rows.append({"trip_id": trip.id, "title": trip.title, "member_id": booking.member_id,
                                     "name": member.name if member else "Former member",
                                     "item": item["name"], "count": left})
        return {"out": rows}


def chase(trip, book) -> None:
    """Once for a trip, when the days the club sets after its last day are over: tell each member who is still
    holding kit what is out."""
    days = book.settings.kit_back_days
    if days is None or trip.kit_late_sent or trip.cancelled or not trip.kit_taken:
        return
    zone = book.settings.zone
    due = datetime.combine(trip_date(trip, None, zone) + timedelta(days=trip.days - 1 + days + 1), time(0),
                           tzinfo=zone)
    if book.now < due:
        return
    trip.kit_late_sent = True
    for booking in trip.going:
        member = book.record.member(booking.member_id)
        if member is None or not member.active:
            continue
        lines = []
        for item in trip.kit:
            left = trip.kit_out(member.id, Trip.kit_key(item["name"]), book.now)
            if left:
                lines.append(f"{item['name']}: {left}")
        if lines:
            book.rows.append(Entry(audit.KIT_LATE, member.id, trip.id, {"lines": "\n".join(lines)}))
