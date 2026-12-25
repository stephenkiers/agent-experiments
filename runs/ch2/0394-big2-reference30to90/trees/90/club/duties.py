"""Duties on a trip, such as washing up: reading the list, putting people down for them, and who does what.

A member who stops going is taken off every duty (`Trip.remove_booking`), but one who dropped out has
them kept for a day first (see kept.py).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from . import notices as tell
from .checks import MISSING
from .clock import write_time
from .notices import Notice
from .records import Duty, Trip, kit_key
from .refusals import Refusal, bad_request, not_found

if TYPE_CHECKING:  # the office imports this module, so only the type names come from it
    from .office import Caller, ClubOffice

NAME_LONGEST = 60


def read_duties(body: dict) -> list[Duty] | None:
    """The duties in a request, or None when the request does not carry any."""
    if "duties" not in body:
        return None
    wanted = body["duties"]
    if not isinstance(wanted, list):
        raise bad_request("The duties must be a list, each with a name and a number of people.", "duties_bad")
    duties, seen = [], set()
    for entry in wanted:
        if not isinstance(entry, dict):
            raise bad_request("Each duty must have a name and a number of people.", "duties_bad")
        name = entry.get("name")
        if not isinstance(name, str):
            raise bad_request("Each duty needs a name written as text.", "duty_name_bad")
        name = name.strip()
        if not 1 <= len(name) <= NAME_LONGEST or len(name.splitlines()) > 1:
            raise bad_request(f"A duty name must be one line of 1 to {NAME_LONGEST} characters.", "duty_name_bad")
        if kit_key(name) in seen:
            raise bad_request(f"The duties list {name} more than once.", "duty_name_twice")
        seen.add(kit_key(name))
        people = entry.get("people")
        if isinstance(people, bool) or not isinstance(people, int) or people < 1:
            raise bad_request("The people wanted for a duty must be a whole number, 1 or more.", "duty_people_bad")
        duties.append(Duty(name, people))
    return duties


def replace_duties(trip: Trip, duties: list[Duty], notices: list[Notice]) -> None:
    """Make these the trip's duties. Who is on one that stays carries over, up to the people now wanted;
    those who lose a duty are told."""
    for old in trip.duties:
        new = next((d for d in duties if d.key == old.key), None)
        kept = old.done_by[:new.people] if new is not None else []
        if new is not None:
            new.done_by = list(kept)
        for member_id in old.done_by[len(kept):]:
            if not trip.is_going(member_id):  # only kept for them: nothing they are doing is changed
                continue
            notices.append(_notice(trip, member_id, old.name, False))
    trip.duties = duties


def _notice(trip: Trip, member_id: int, duty: str, put_down: bool, own: bool = False) -> Notice:
    who = "yourself" if own else "you"
    action = f"put {who} down for" if put_down else f"taken {who} off"
    details = {"duty": duty, "duty_action": action}
    if own:
        details["doer"] = "You have"
    return Notice(tell.DUTY, member_id, trip.id, details, by=member_id if own else None)


def duty_lines(trip: Trip, record, viewer) -> list[dict]:
    lines = []
    for duty in trip.duties:
        people = []
        for member_id in sorted(duty.done_by, key=lambda m: not trip.is_going(m)):  # kept ones come last
            member = record.member(member_id)
            until = trip.kept_until(member_id)
            people.append({"member_id": member_id,
                           "name": member.name_seen_by(viewer) if member else "Former member",
                           "kept_until": write_time(until) if until is not None else None})
        lines.append({"name": duty.name, "people": duty.people, "free": duty.free, "done_by": people})
    return lines


def duty_sheet_lines(trip: Trip, names_of) -> str:
    """One line a duty for the end of the trip sheet; empty for a trip with none."""
    return "".join(f"{_one_line(duty.name)}: {', '.join(_one_line(names_of(m)) for m in duty.done_by if trip.is_going(m)) or 'nobody'}\n"
                   for duty in trip.duties)


def duties_note_line(trip: Trip, member_id: int) -> str:
    """The last line of a joining note; empty for someone with no duties."""
    mine = [_one_line(duty.name) for duty in trip.duties if member_id in duty.done_by]
    return "Duties: " + ", ".join(mine) + "\n" if mine else ""


def _one_line(text: str) -> str:
    return " ".join(text.split())


class DutyDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def show(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            if not (viewer.organiser or trip.is_going(viewer.id)):
                raise Refusal(403, "Only an organiser or someone going can see the duties.", "not_on_trip")
            return {"duties": duty_lines(trip, places.record, viewer)}

    def take(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            asker = self.office._who(places, caller)
            member, for_someone_else = self.office._member_acted_for(asker, body)
            trip = self.office._trip(trip_id)
            name = body.get("name", MISSING)
            if not isinstance(name, str):
                raise bad_request("Please give the name of the duty.", "duty_name_bad")
            take = body.get("take", True)
            if not isinstance(take, bool):
                raise bad_request("Whether to take the duty must be true or false.", "take_bad")
            wanted = kit_key(name)
            duty = next((d for d in trip.duties if d.key == wanted), None)
            if duty is None:
                raise not_found("duty")
            with self.office._refusal_logged(places, asker, "changed a member's duties", member=member, trip=trip):
                if not trip.is_open(places.now):
                    raise Refusal(409, "This trip is cancelled or has started, so its duties cannot change.",
                                  "trip_closed")
                on_it = member.id in duty.done_by
                begun = self.office._begin(places)
                if take and not on_it:
                    if not trip.is_going(member.id):
                        who = "Someone" if for_someone_else else "You"
                        raise Refusal(409, f"{who} must be going on the trip to have a duty.", "not_going")
                    if duty.free < 1:
                        raise Refusal(409, f"{duty.name} has all the people it needs.", "duty_full")
                    duty.done_by.append(member.id)
                elif not take and on_it:
                    duty.done_by.remove(member.id)
                else:
                    return self._answer(places, trip, duty, asker)
            places.notices.append(_notice(trip, member.id, duty.name, take, own=not for_someone_else))
            self.office._log_if_changed(places, begun, asker, "changed a member's duties", member=member, trip=trip)
            return self._answer(places, trip, duty, asker)

    @staticmethod
    def _answer(places, trip: Trip, duty: Duty, viewer) -> dict:
        return duty_lines(trip, places.record, viewer)[trip.duties.index(duty)]


def duty_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    desk = DutyDesk(office)
    return [("GET", r"/trips/(\d+)/duties", lambda caller, body, query, trip_id: desk.show(caller, trip_id)),
            ("POST", r"/trips/(\d+)/duties", lambda caller, body, query, trip_id: desk.take(caller, trip_id, body))]
