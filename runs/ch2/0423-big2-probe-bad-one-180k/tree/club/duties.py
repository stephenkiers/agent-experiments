"""Duties on a trip: who washes up."""

from __future__ import annotations

from . import audit, checks
from .audit import Entry
from .refusals import Refusal, bad_request, not_found, organisers_only


def routes(office):
    return [
        ("POST", r"/trips/(\d+)/duties", lambda caller, body, query, trip_id: take(office, caller, int(trip_id), body)),
        ("GET", r"/trips/(\d+)/duties", lambda caller, body, query, trip_id: show(office, caller, int(trip_id))),
    ]


def _tell(book, trip, member_id: int, duty: str, putting: bool) -> None:
    action = "put you down for" if putting else "taken you off"
    book.rows.append(Entry(audit.DUTY, member_id, trip.id, {"duty": duty, "action": action}))


def replace(office, book, trip, wanted: list[dict]) -> None:
    """Install a new list of duties: fewer people take off the latest, a duty left out takes everyone off."""
    old = {checks.duty_key(item["name"]): item for item in trip.duties}
    kept = {checks.duty_key(item["name"]) for item in wanted}
    for key, item in old.items():
        if key not in kept:
            for member_id in item["done_by"]:
                _tell(book, trip, member_id, item["name"], False)
    new = []
    for item in wanted:
        before = old.get(checks.duty_key(item["name"]))
        done = list(before["done_by"]) if before else []
        for member_id in done[item["people"]:]:
            _tell(book, trip, member_id, item["name"], False)
        new.append({"name": item["name"], "people": item["people"], "done_by": done[:item["people"]]})
    trip.duties = new


def take(office, caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        asker = office._who(book, caller)
        trip = office._trip(trip_id)
        name, taking = body.get("name"), body.get("take", True)
        wanted = body.get("member_id", asker.id)
        if "member_id" in body and (isinstance(wanted, bool) or not isinstance(wanted, int)):
            raise bad_request("The member must be given by member number.", "member_id_bad")
        if wanted != asker.id and not asker.organiser:
            raise organisers_only()
        if not isinstance(name, str):
            raise bad_request("Please give the name of the duty.", "name_bad")
        if not isinstance(taking, bool):
            raise bad_request("Whether to take the duty must be true or false.", "take_bad")
        member = asker if wanted == asker.id else office.record.member(wanted)
        if member is None or not member.active:
            raise not_found("member")
        duty = next((item for item in trip.duties if checks.duty_key(item["name"]) == checks.duty_key(name)), None)
        if duty is None:
            raise not_found("duty")
        mine = member.id == asker.id
        office._intend(book, asker, ("put themselves down for a duty" if taking else "took themselves off a duty") if mine
                       else ("put a member down for a duty" if taking else "took a member off a duty"),
                       member=member, trip=trip)
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so its duties cannot change.", "trip_cancelled")
        if trip.has_started(book.now):
            raise Refusal(409, "This trip has already started, so its duties cannot change.", "trip_started")
        if not trip.is_going(member.id):
            who = "You are" if member.id == asker.id else f"{member.name} is"
            raise Refusal(409, f"{who} not going on this trip, so a duty cannot be taken.", "not_going")
        here = member.id in duty["done_by"]
        if taking:
            if here:
                return {}
            if len(duty["done_by"]) >= duty["people"]:
                raise Refusal(409, f"{duty['name']} has all the people it needs.", "duty_full")
            duty["done_by"].append(member.id)
        else:
            if not here:
                return {}
            duty["done_by"].remove(member.id)
        _tell(book, trip, member.id, duty["name"], taking)
        other = member.id != asker.id
        office._did(book, asker, ("put a member down for a duty" if taking else "took a member off a duty") if other
                    else ("put themselves down for a duty" if taking else "took themselves off a duty"),
                    member=member, trip=trip)
        return {}


def show(office, caller, trip_id: int) -> dict:
    with office._work() as book:
        viewer = office._who(book, caller)
        trip = office._trip(trip_id)
        if not viewer.organiser and not trip.is_going(viewer.id):
            raise Refusal(403, "Only organisers and people going on the trip can see its duties.", "not_going")
        rows = []
        for duty in trip.duties:
            people = []
            for member_id in trip.kept_last(duty["done_by"]):
                person = office.record.member(member_id)
                people.append({"member_id": member_id,
                               "name": person.shown_to(viewer) if person else "Former member",
                               "kept_until": trip.kept_until(member_id)})
            rows.append({"name": duty["name"], "people": duty["people"],
                         "free": duty["people"] - len(duty["done_by"]), "done_by": people})
        return {"duties": rows}
