"""How a walk went: one star rating and comment per member who went, kept on the trip.

What someone sent counts only while they are going and not marked absent; marking them absent hides
it, and putting the mark right brings it back.
"""

from __future__ import annotations

from datetime import datetime, timedelta, tzinfo
from fractions import Fraction

from .clock import local_date, trip_date
from .records import ClubRecord, Member, Trip
from .refusals import Refusal, bad_request

MOST_COMMENT = 1000
OPEN_DAYS = 14
LOW = 2
HIDE_BELOW = 3     # fewer answers than this and only organisers see the average


def may_send(trip: Trip, member: Member) -> bool:
    booking = trip.booking_of(member.id) if trip.is_going(member.id) else None
    return booking is not None and booking.present is not False


def check(body: object) -> tuple[int, str]:
    if not isinstance(body, dict):
        raise bad_request("Please give stars from 1 to 5, and a comment if you like.", "stars_bad")
    stars = body.get("stars")
    if isinstance(stars, bool) or not isinstance(stars, int) or not 1 <= stars <= 5:
        raise bad_request("The stars must be a whole number from 1 to 5.", "stars_bad")
    comment = body.get("comment", "")
    if not isinstance(comment, str) or len(comment.strip()) > MOST_COMMENT:
        raise bad_request(f"The comment must be text of up to {MOST_COMMENT} characters.", "comment_bad")
    return stars, comment.strip()


def refuse_if_closed(trip: Trip, member: Member, now: datetime, zone: tzinfo) -> None:
    if trip.cancelled:
        raise Refusal(409, "This trip was cancelled, so it has no feedback.", "trip_cancelled")
    if not trip.has_started(now):
        raise Refusal(409, "This trip has not started yet, so please send your feedback afterwards.",
                      "trip_not_started")
    last_day = trip_date(trip, member, zone) + timedelta(days=OPEN_DAYS)
    if local_date(now, member, zone) > last_day:
        raise Refusal(409, f"Feedback closed {OPEN_DAYS} days after the trip.", "feedback_closed")


def counted(record: ClubRecord, trip: Trip) -> list[dict]:
    """The entries that count, oldest first."""
    out = []
    for entry in trip.feedback:
        booking = next((b for b in trip.going if b.member_id == entry["member_id"]), None)
        if booking is not None and booking.present is not False:
            out.append(entry)
    return out


def average(entries: list[dict]) -> float | None:
    if not entries:
        return None
    tenths = Fraction(sum(e["stars"] for e in entries) * 10, len(entries))
    return (tenths + Fraction(1, 2)).__floor__() / 10


def stars_of(trip: Trip, member: Member) -> int | None:
    booking = next((b for b in trip.going if b.member_id == member.id), None)
    if booking is None or booking.present is False:
        return None
    return next((e["stars"] for e in trip.feedback if e["member_id"] == member.id), None)


def mine(trip: Trip, member: Member) -> dict | None:
    entry = next((e for e in trip.feedback if e["member_id"] == member.id), None)
    return {"stars": entry["stars"], "comment": entry["comment"]} if entry else None
