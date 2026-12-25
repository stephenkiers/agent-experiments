"""A member's times away: days when they cannot go on a trip, so cannot sign up and are passed over.

Each is {"from": "YYYY-MM-DD", "to": "YYYY-MM-DD"}, both days included, on the member's own calendar
(or else the club's). A trip falls in one when the trip's days and the time away share a day.
"""

from __future__ import annotations

from datetime import date, datetime

from .away_days import read_day
from .clock import member_zone
from .records import Member, Trip
from .refusals import Refusal, bad_request
from .settings import ClubSettings
from .trip_days import days_of

MOST = 20


def read_away(body: dict) -> list[dict]:
    """The `away` of a request, checked and put in order; refuses with 400 if anything is wrong."""
    items = body.get("away")
    if not isinstance(items, list):
        raise bad_request("Please give `away` as a list of times away, each with a `from` and a `to` day.",
                          "away_bad")
    if len(items) > MOST:
        raise bad_request(f"There can be at most {MOST} times away.", "away_too_many")
    found = []
    for item in items:
        first = read_day(item.get("from")) if isinstance(item, dict) else None
        last = read_day(item.get("to")) if isinstance(item, dict) else None
        if first is None or last is None:
            raise bad_request("Each time away needs a `from` and a `to` that are days written as YYYY-MM-DD, "
                              "such as 2027-05-01.", "away_date_bad")
        if last < first:
            raise bad_request("A time away cannot end before it begins.", "away_order_bad")
        found.append({"from": first.isoformat(), "to": last.isoformat()})
    return sorted(found, key=lambda each: (each["from"], each["to"]))


def merged(one: list[dict], other: list[dict]) -> list[dict]:
    """The times of both, each once, in order."""
    both = {(each["from"], each["to"]) for each in [*one, *other]}
    return [{"from": first, "to": last} for first, last in sorted(both)]


def still_to_come(member: Member, now: datetime, settings: ClubSettings) -> list[dict]:
    """Those not over yet on the member's calendar today, by `from` and then `to`."""
    today = now.astimezone(member_zone(member.timezone, settings.zone)).date().isoformat()
    return [dict(each) for each in sorted(member.away, key=lambda e: (e["from"], e["to"])) if each["to"] >= today]


def time_away_for(trip: Trip, member: Member | None, settings: ClubSettings) -> dict | None:
    """The first time away (by `from`, then `to`) that shares a day with the trip; None if none."""
    if member is None or not member.away:
        return None
    first, last = days_of(trip, member, settings)
    for each in sorted(member.away, key=lambda e: (e["from"], e["to"])):
        if date.fromisoformat(each["from"]).toordinal() <= last and first <= date.fromisoformat(each["to"]).toordinal():
            return each
    return None


def is_away(trip: Trip, member: Member | None, settings: ClubSettings) -> bool:
    return time_away_for(trip, member, settings) is not None


def away_refusal(each: dict) -> Refusal:
    return Refusal(409, f"You are away from {each['from']} to {each['to']}, and this trip falls in that time, "
                        "so you cannot sign up for it.", "away")
