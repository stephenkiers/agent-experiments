"""Turns results into reply bodies, showing each caller only what they may see."""

from walking import rules
from walking.domain import Member
from walking.trips import Attendee, Standing, TripDetail, TripSummary

type JsonValue = None | bool | int | str | list[JsonValue] | dict[str, JsonValue]
type JsonObject = dict[str, JsonValue]


def standing(value: Standing) -> JsonObject:
    """A booking's status, with its waiting position if it has one. Cannot fail."""
    body: JsonObject = {"status": value.status.value}
    if value.position is not None:
        body["position"] = value.position
    return body


def summary(value: TripSummary) -> JsonObject:
    """The parts of a trip that every member may see. Cannot fail."""
    trip = value.trip
    return {
        "id": trip.id,
        "title": trip.title,
        "starts_at": trip.starts_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "places": trip.places,
        "places_taken": value.places_taken,
        "cancelled": trip.cancelled,
    }


def _full(attendee: Attendee) -> JsonValue:
    member = attendee.member
    return {
        "member_id": member.id,
        "name": member.name,
        "phone": member.phone,
        "guest_name": attendee.guest_name,
    }


def _short(attendee: Attendee, own: bool) -> JsonValue:
    guest = attendee.guest_name
    return {
        "name": rules.short_name(attendee.member.name),
        "guest_name": None if guest is None else rules.short_name(guest),
        "you": own,
    }


def detail(value: TripDetail, caller: Member) -> JsonObject:
    """One trip as `caller` may see it. Cannot fail.

    Organisers see full names and phone numbers. A member with a place sees short
    names of those going. Anyone else sees only the numbers.
    """
    body = summary(value.summary)
    mine: JsonValue = None
    if value.standing is not None:
        mine = standing(value.standing) | {"guest_name": value.standing.guest_name}
    body["your_booking"] = mine
    if caller.organiser:
        body["going"] = [_full(a) for a in value.going]
        body["waiting"] = [_full(a) for a in value.waiting]
        body["contacts"] = [member.id for member in value.contacts]
    elif any(a.member.id == caller.id for a in value.going):
        body["going"] = [_short(a, a.member.id == caller.id) for a in value.going]
    return body
