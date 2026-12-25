"""Signing up a whole group in one call."""

from __future__ import annotations

from . import audit, checks, meal_input
from .core import hut_of
from .records import Trip
from .refusals import Refusal, bad_request, not_found

MOST = 30


def routes(office):
    return [("POST", r"/trips/(\d+)/signups", lambda caller, body, query, trip_id: sign_up(office, caller, int(trip_id), body))]


def guest_fields(office, body: dict) -> tuple[str | None, dict, bool | None]:
    """What a sign-up says about a guest and a bed: (guest name, guest details, bed or None when not said).
    Anything a sign-up would refuse as bad is refused with 400."""
    guest_name = checks.text(body, "guest_name", "guest's name", required=False) or None
    details = {}
    if "guest_diet" in body:
        diet = body["guest_diet"]
        if diet is not None and not isinstance(diet, str):
            raise bad_request("The guest's diet must be written as text.", "guest_diet_bad")
        diet = (diet or "none").strip().lower()
        if diet not in office.settings.meals.known_diets():
            raise bad_request("That diet is not one the club plans meals for.", "guest_diet_bad")
        details["guest_diet"] = diet
    if "guest_allergies" in body:
        details["guest_allergies"] = (
            [] if body["guest_allergies"] is None else meal_input.words(body["guest_allergies"], "guest's allergies"))
    if "guests" in body and body["guests"] is not None:
        details["guests"] = _guest_list(office, body, guest_name)
    bed = body.get("bed")
    if "bed" in body and not isinstance(bed, bool):
        raise bad_request("Whether a bed is needed must be true or false.", "bed_bad")
    return guest_name, details, bed if "bed" in body else None


def _guest_list(office, body: dict, guest_name) -> list[dict]:
    wanted = body["guests"]
    if not isinstance(wanted, list):
        raise bad_request("The guests must be a list.", "guests_bad")
    if guest_name:
        raise bad_request("Give either guest_name or guests, not both.", "guests_and_name")
    if wanted and office.settings.guest_limit < 1:
        raise bad_request("This club does not take guests on its trips.", "guests_not_allowed")
    if len(wanted) > office.settings.guest_limit:
        raise bad_request(f"At most {office.settings.guest_limit} guests may come on one booking.", "too_many_guests")
    out, seen = [], set()
    for item in wanted:
        if not isinstance(item, dict):
            raise bad_request("Each guest must be given with a name.", "guests_bad")
        name = checks.text(item, "name", "guest's name")
        if not name:
            raise bad_request("Please give the guest's name.", "name_required")
        if name.lower() in seen:
            raise bad_request("The same guest is in the list twice.", "guests_twice")
        seen.add(name.lower())
        said = {}
        if "diet" in item:
            said["guest_diet"] = item["diet"]
        if "allergies" in item:
            said["guest_allergies"] = item["allergies"]
        _, one, _ = guest_fields(office, said)
        entry = {"name": name}
        if "guest_diet" in one:
            entry["diet"] = one["guest_diet"]
        if "guest_allergies" in one:
            entry["allergies"] = one["guest_allergies"]
        out.append(entry)
    return out


def _read(office, body: dict) -> list[dict]:
    people = body.get("people") if isinstance(body, dict) else None
    if not isinstance(people, list) or not 1 <= len(people) <= MOST:
        raise bad_request(f"Give a list of 1 to {MOST} people to sign up.", "people_bad")
    for flag in ("all_or_none", "together"):
        if flag in body and not isinstance(body[flag], bool):
            raise bad_request(f"{flag} must be true or false.", f"{flag}_bad")
    entries, seen = [], set()
    for item in people:
        if not isinstance(item, dict):
            raise bad_request("Each person must say who they are with a member number.", "people_bad")
        member_id = item.get("member_id")
        if isinstance(member_id, bool) or not isinstance(member_id, int):
            raise bad_request("Each person must be given by their member number.", "member_id_bad")
        member = office.record.member(member_id)
        if member is None or not member.active:
            raise bad_request(f"Member {member_id} is not a member of the club.", "member_id_bad")
        if member_id in seen:
            raise bad_request("The same member is in the list twice.", "people_twice")
        seen.add(member_id)
        name, details, bed = guest_fields(office, item)
        if name and office.settings.guest_limit < 1:
            raise bad_request("This club does not take guests on its trips.", "guests_not_allowed")
        entries.append({"member": member, "guest_name": name, "details": details, "bed": bed})
    return entries


def sign_up(office, caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        asker = office._who(book, caller)
        trip = office._trip(trip_id)
        office._organiser(book, caller)
        entries = _read(office, body)
        office._intend(book, asker, "signed up a member", trip=trip)
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so nobody can join it.", "trip_cancelled")
        if trip.has_started(book.now):
            raise Refusal(409, "This trip has already started, so it is too late to sign up.", "trip_started")
        all_or_none = body.get("all_or_none", False)
        first = len(book.rows)
        refused: dict[int, str] = {}
        for entry in entries:
            member = entry["member"]
            if trip.lookup(member.id) is not None:
                continue
            try:
                book.update_entry(trip, member, entry["guest_name"], True, entry["details"], entry["bed"], False)
            except Refusal as problem:
                refused[member.id] = problem.message
                if all_or_none:
                    raise Refusal(409, f"{member.name} could not be signed up ({problem.message}), "
                                       "so nobody was.", "group_not_all_going")
                continue
            if all_or_none and not trip.is_going(member.id):
                raise Refusal(409, f"{member.name} would have to wait for a place, so nobody was signed up.",
                              "group_not_all_going")
            office._did(book, asker, "signed up a member", member=member, trip=trip)
        book.rows[first:] = [row for row in book.rows[first:]
                             if not (row.member_id == asker.id and row.kind in (audit.BOOKED, audit.PUT_ON_WAITING))]
        results = []
        for entry in entries:
            member_id = entry["member"].id
            found = trip.lookup(member_id)
            if found is None:
                results.append({"member_id": member_id, "status": "refused", "message": refused.get(member_id, "")})
            elif found in trip.going:
                results.append({"member_id": member_id, "status": "going"})
            else:
                results.append({"member_id": member_id, "status": "waiting",
                                "position": [b.member_id for b in trip.waiting].index(member_id) + 1})
        if body.get("together", False):
            ids = [one["member_id"] for one in results if one["status"] != "refused"]
            if len(ids) >= 2:
                hut = hut_of(trip)
                merged = set(ids).union(*[set(g) for g in hut.groups if set(g) & set(ids)])
                hut.groups = [g for g in hut.groups if not set(g) & set(ids)] + [sorted(merged)]
        return {"results": results}
