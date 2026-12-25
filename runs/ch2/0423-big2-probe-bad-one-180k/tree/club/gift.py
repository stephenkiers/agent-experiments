"""Giving a place on a trip to another member."""

from __future__ import annotations

from . import audit
from .audit import Entry
from .core import GOING
from .limits import find_by_either, trim_key
from .records import Booking
from .refusals import Refusal, bad_request


def routes(office):
    return [
        ("POST", r"/trips/(\d+)/give", lambda caller, body, query, trip_id: give(office, caller, int(trip_id), body)),
        ("POST", r"/trips/(\d+)/take", lambda caller, body, query, trip_id: take(office, caller, int(trip_id))),
    ]


def _oldest(trip, member_id: int):
    return next((one for one in trip.gifts if one["to"] == member_id), None)


def offered_by(office, trip, viewer) -> str | None:
    """The name of the member whose place the viewer would take, or None."""
    one = _oldest(trip, viewer.id)
    giver = office.record.member(one["giver"]) if one else None
    return giver.shown_to(viewer) if giver else None


def _refusal(office, book, trip, member) -> Refusal | None:
    """What would stop this member signing up for the trip themselves, leaving out a full trip, a full
    waiting list and sign-ups that are closed."""
    from . import history
    try:
        if (office.settings.emergency_required and member.emergency is None):
            raise Refusal(409, "Please give an emergency contact before you take a place on a trip.",
                          "emergency_required")
        lacking = history.missing(office, book, trip, member)
        if lacking:
            have = history.walks(office, book, member, trip.needs_trips_grade)
            kind = f" {trip.needs_trips_grade}" if trip.needs_trips_grade else ""
            raise Refusal(409, f"This trip needs {trip.needs_trips}{kind} walks and you have done {have}.",
                          "walks_missing")
        book._refuse_if_not_open_yet(trip, member)
        book._refuse_if_away(trip, member)
        book._refuse_clash(trip, member)
    except Refusal as refusal:
        return refusal
    return None


def give(office, caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        giver = office._who(book, caller)
        trip = office._trip(trip_id)
        if "to" not in body or not (body["to"] is None or isinstance(body["to"], str)):
            raise bad_request("Please give the email address to offer the place to, or null to take it back.",
                              "to_bad")
        wanted = body["to"]
        if wanted is not None and trim_key(wanted) in {trim_key(one) for one in (giver.email, giver.second_email) if one}:
            raise bad_request("That is your own address, so there is nobody to give the place to.", "to_self")
        office._intend(book, giver, "changed who they offered their place to", member=giver, trip=trip)
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so its places cannot be given.", "trip_cancelled")
        if trip.has_started(book.now):
            raise Refusal(409, "This trip has already started, so its places cannot be given.", "trip_started")
        if not trip.is_going(giver.id):
            raise Refusal(409, "You are not going on this trip, so you have no place to give.", "not_going")
        before = next((one for one in trip.gifts if one["giver"] == giver.id), None)
        target = find_by_either(office.record, wanted) if wanted else None
        if target is not None and (trip.is_going(target.id) or _refusal(office, book, trip, target)):
            target = None
        if target is not None and before is not None and before["to"] == target.id:
            return {}
        if before is None and target is None:
            return {}
        if before is not None:
            trip.gifts.remove(before)
        if target is not None:
            trip.gifts.append({"giver": giver.id, "to": target.id})
            book.rows.append(Entry(audit.PLACE_GIVEN, target.id, trip.id, {"giver": giver.shown_to(target)}))
        office._did(book, giver, "changed who they offered their place to", member=giver, trip=trip)
        return {}


def take(office, caller, trip_id: int) -> dict:
    with office._work() as book:
        member = office._who(book, caller)
        trip = office._trip(trip_id)
        office._intend(book, member, "took a place that was given", member=member, trip=trip)
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so nobody can take a place on it.", "trip_cancelled")
        if trip.has_started(book.now):
            raise Refusal(409, "This trip has already started, so a place can no longer be taken.", "trip_started")
        one = _oldest(trip, member.id)
        if one is None:
            raise Refusal(409, "Nobody has offered you a place on this trip.", "no_gift")
        refusal = _refusal(office, book, trip, member)
        if refusal is not None:
            raise refusal
        old = next(item for item in trip.going if item.member_id == one["giver"])
        giver = office.record.member(old.member_id)
        found = trip.lookup(member.id)
        if found is not None:
            trip.waiting.remove(found)
        office.record.old_waiting_positions.pop(f"{trip.id}:{member.id}", None)
        trip.going[trip.going.index(old)] = Booking(member.id, None)
        book._let_go(trip, old)
        trip.gifts[:] = [item for item in trip.gifts if item["giver"] != old.member_id and item["to"] != member.id]
        if trip.offer and trip.offer.holder == member.id:
            trip.offer.holder = None
            trip.offer.expires_at = None
        book.refresh_totals(trip)
        if giver is not None:
            book.rows.append(Entry(audit.PLACE_TAKEN_OVER, giver.id, trip.id, {"taker": member.shown_to(giver)}))
        office._did(book, member, "took a place that was given", member=member, trip=trip)
        return {"status": GOING}
