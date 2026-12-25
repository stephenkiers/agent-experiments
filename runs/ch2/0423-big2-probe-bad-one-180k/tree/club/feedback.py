"""How was it: stars and a comment from those who went."""

from __future__ import annotations

from . import audit
from .audit import Entry
from .clock import date_for, trip_date, write_time
from .refusals import Refusal, bad_request


def routes(office):
    return [
        ("PUT", r"/trips/(\d+)/feedback", lambda caller, body, query, trip_id: put(office, caller, int(trip_id), body)),
        ("GET", r"/trips/(\d+)/feedback", lambda caller, body, query, trip_id: get(office, caller, int(trip_id))),
    ]


def may_send(trip, member_id: int) -> bool:
    """Going and not marked absent."""
    if not trip.is_going(member_id):
        return False
    mark = trip.register.get(member_id)
    return mark is None or mark["present"] is not False


def counted(trip) -> list[dict]:
    """What counts and shows: only from those who may send it, oldest first."""
    return [one for one in trip.feedback if may_send(trip, one["member_id"])]


def stars_of(trip, member_id: int) -> int | None:
    one = next((item for item in counted(trip) if item["member_id"] == member_id), None)
    return None if one is None else one["stars"]


def average(items: list[dict]) -> float | None:
    if not items:
        return None
    total, count = sum(one["stars"] for one in items), len(items)
    return ((total * 20 + count) // (2 * count)) / 10   # tenths, an exact half going up


def put(office, caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        member = office._who(book, caller)
        trip = office._trip(trip_id)
        if not may_send(trip, member.id):
            raise Refusal(403, "Only people who are going on this trip, and not marked absent, can give feedback.",
                          "not_going")
        stars, comment = body.get("stars"), body.get("comment")
        if isinstance(stars, bool) or not isinstance(stars, int) or not 1 <= stars <= 5:
            raise bad_request("The stars must be a whole number from 1 to 5.", "stars_bad")
        if comment is None:
            comment = ""
        if not isinstance(comment, str) or len(comment) > 1000:
            raise bad_request("The comment must be text of up to 1000 characters.", "comment_bad")
        office._intend(book, member, "gave stars", member=member, trip=trip)
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so there is nothing to give feedback on.",
                          "trip_cancelled")
        if not trip.has_started(book.now):
            raise Refusal(409, "This trip has not started yet, so it is too early for feedback.", "trip_not_started")
        zone = book.settings.zone
        last = trip_date(trip, member, zone).toordinal() + 14
        if date_for(member, book.now, zone).toordinal() > last:
            raise Refusal(409, "It is more than 14 days since this trip, so feedback is closed.", "feedback_closed")
        before = next((one for one in trip.feedback if one["member_id"] == member.id), None)
        was_low = before is not None and before["stars"] <= 2
        different = before is None or (before["stars"], before["comment"]) != (stars, comment)
        if before is not None:
            trip.feedback.remove(before)
        trip.feedback.append({"member_id": member.id, "stars": stars, "comment": comment, "at": write_time(book.now)})
        if stars <= 2 and not was_low:
            report = f"Stars: {stars}" + (f"\nComment: {comment}" if comment else "")
            book.rows.append(Entry(audit.LOW_STARS, None, trip.id, {"report": report}))
        if different:
            office._did(book, member, "gave stars", member=member, trip=trip)
        return {}


def get(office, caller, trip_id: int) -> dict:
    with office._work() as book:
        viewer = office._who(book, caller)
        trip = office._trip(trip_id)
        sender = may_send(trip, viewer.id)
        leads = trip.leader_id == viewer.id
        if not (viewer.organiser or leads or sender):
            raise Refusal(403, "Only people who went on this trip can see its feedback.", "not_going")
        items = counted(trip)
        reply = {"count": len(items)}
        enough = viewer.organiser or len(items) >= 3
        reply["average"] = average(items) if enough else None
        if viewer.organiser:
            reply["entries"] = []
            for one in items:
                person = office.record.member(one["member_id"])
                reply["entries"].append({"member_id": one["member_id"], "name": person.name if person else "Former member",
                                         "stars": one["stars"], "comment": one["comment"], "at": one["at"]})
        elif leads:
            shown = [{"stars": one["stars"], "comment": one["comment"]} for one in items] if enough else []
            reply["entries"] = sorted(shown, key=lambda one: (-one["stars"], one["comment"]))
        if sender:
            mine = next((one for one in items if one["member_id"] == viewer.id), None)
            reply["mine"] = None if mine is None else {"stars": mine["stars"], "comment": mine["comment"]}
        return reply
