"""Times when a member is away, so they are not put on a trip, or moved up for one, that falls in them."""

from __future__ import annotations

import re
from datetime import date, timedelta

from .clock import date_for, trip_date
from .refusals import Refusal, bad_request, not_found

MOST = 20


def routes(office):
    return [
        ("PUT", r"/me/away", lambda caller, body, query: put_mine(office, caller, body)),
        ("PUT", r"/members/(\d+)/away",
         lambda caller, body, query, member_id: put_theirs(office, caller, int(member_id), body)),
    ]


def read(body: dict) -> list[dict]:
    """The list of times away in a body, each {"from", "to"} (both days included). Raises a 400."""
    away = body.get("away")
    if not isinstance(away, list):
        raise bad_request("Please give the times away as a list of from and to dates.", "away_bad")
    if len(away) > MOST:
        raise bad_request(f"There can be at most {MOST} times away.", "away_too_many")
    rows = []
    for item in away:
        days = []
        for key in ("from", "to"):
            value = item.get(key) if isinstance(item, dict) else None
            try:
                if not (isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)):
                    raise ValueError
                days.append(date.fromisoformat(value).isoformat())
            except ValueError:
                raise bad_request(f"The {key} of a time away must be a real day written like 2027-05-01.",
                                  "away_date_bad") from None
        if days[1] < days[0]:
            raise bad_request("A time away cannot end before it begins.", "away_order_bad")
        rows.append({"from": days[0], "to": days[1]})
    return rows


def meeting(trip, member, zone, away=None) -> dict | None:
    """The first of the member's times away that has a day in common with the trip (by their calendar)."""
    if member is None:
        return None
    first = trip_date(trip, member, zone)
    last = first + timedelta(days=trip.days - 1)
    found = [one for one in (member.away if away is None else away)
             if one["from"] <= last.isoformat() and first.isoformat() <= one["to"]]
    return min(found, key=lambda one: (one["from"], one["to"])) if found else None


def shown(member, now, zone) -> list[dict]:
    """The times away that are not over yet, by `from` and then `to`."""
    today = date_for(member, now, zone).isoformat()
    return [dict(one) for one in sorted(member.away, key=lambda one: (one["from"], one["to"]))
            if one["to"] >= today]


def going(office, book, member) -> list[dict]:
    """The trips to come, not cancelled, that the member is going on and that fall in their time away."""
    rows = []
    for trip in sorted(office.record.trips.values(), key=lambda one: (one.starts_at, one.id)):
        if trip.cancelled or trip.has_started(book.now) or not trip.is_going(member.id):
            continue
        if meeting(trip, member, office.settings.zone):
            rows.append({"id": trip.id, "title": trip.title})
    return rows


def _answer(office, book, member) -> dict:
    return {"away": shown(member, book.now, office.settings.zone), "going": going(office, book, member)}


def put_mine(office, caller, body: dict) -> dict:
    with office._work() as book:
        member = office._who(book, caller)
        return _set(office, book, member, member, body)


def put_theirs(office, caller, member_id: int, body: dict) -> dict:
    with office._work() as book:
        organiser = office._organiser(book, caller)
        rows = read(body)
        member = office.record.member(member_id)
        if member is None or not member.active:
            raise not_found("member")
        return _set(office, book, organiser, member, body, rows)


def _set(office, book, by, member, body, rows=None) -> dict:
    rows = read(body) if rows is None else rows
    if sorted((one["from"], one["to"]) for one in rows) != sorted((one["from"], one["to"]) for one in member.away):
        member.away = rows
        office._did(book, by, "changed a member's time away" if by.id != member.id else "changed their time away",
                    member=member)
    return _answer(office, book, member)
