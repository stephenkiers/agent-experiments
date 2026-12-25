"""Club kit to borrow on a trip: reading the list, taking and giving back, and who has what.

The rules for leaving a trip live with the places (`Trip.remove_booking` frees a leaver's kit).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .checks import MISSING
from .records import KitItem, Member, Trip, kit_key
from .refusals import Refusal, bad_request, not_found

if TYPE_CHECKING:  # the office imports this module, so only the type names come from it
    from .office import Caller, ClubOffice

NAME_LONGEST = 60


def read_kit(body: dict) -> list[KitItem] | None:
    """The kit list in a request, or None when the request does not carry one."""
    if "kit" not in body:
        return None
    wanted = body["kit"]
    if not isinstance(wanted, list):
        raise bad_request("The kit must be a list of items, each with a name and a count.", "kit_bad")
    items, seen = [], set()
    for entry in wanted:
        if not isinstance(entry, dict):
            raise bad_request("Each kit item must have a name and a count.", "kit_bad")
        name = entry.get("name")
        if not isinstance(name, str):
            raise bad_request("Each kit item needs a name written as text.", "kit_name_bad")
        name = name.strip()
        if not 1 <= len(name) <= NAME_LONGEST or len(name.splitlines()) > 1:
            raise bad_request(f"A kit name must be one line of 1 to {NAME_LONGEST} characters.", "kit_name_bad")
        if kit_key(name) in seen:
            raise bad_request(f"The kit lists {name} more than once.", "kit_name_twice")
        seen.add(kit_key(name))
        count = entry.get("count")
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise bad_request("Each kit count must be a whole number, 1 or more.", "kit_count_bad")
        items.append(KitItem(name, count))
    return items


def replace_kit(trip: Trip, items: list[KitItem]) -> None:
    """Refuse (changing nothing) a list with less of an item than is taken, or without one that is."""
    new = {item.key: item for item in items}
    for old in trip.kit:
        taken = sum(old.taken.values())
        if not taken:
            continue
        if old.key not in new:
            raise Refusal(409, f"Somebody has {old.name}, so it cannot be dropped from the kit.", "kit_taken")
        if new[old.key].count < taken:
            raise Refusal(409, f"{taken} of {old.name} have been taken, so there cannot be fewer than that.",
                          "kit_taken")
    for item in items:
        before = next((old for old in trip.kit if old.key == item.key), None)
        if before is not None:
            item.taken = before.taken
    trip.kit = items


def kit_lines(trip: Trip) -> list[dict]:
    return [{"name": item.name, "count": item.count, "free": item.free} for item in trip.kit]


def kit_sheet_line(trip: Trip) -> str:
    """The last line of the trip sheet; empty for a trip with no kit."""
    if not trip.kit:
        return ""
    taken = [f"{item.name} {sum(item.taken.values())}" for item in trip.kit if sum(item.taken.values())]
    return "Kit: " + (", ".join(taken) or "none") + "\n"


class KitDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def show(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            if not (viewer.organiser or trip.is_going(viewer.id)):
                raise Refusal(403, "Only an organiser or someone going can see the kit.", "not_on_trip")
            record = places.record
            entries = []
            for item in trip.kit:
                entry = {"name": item.name, "count": item.count, "free": item.free,
                         "mine": item.taken.get(viewer.id, 0)}
                if viewer.organiser:
                    entry["taken_by"] = [
                        {"member_id": booking.member_id,
                         "name": record.member(booking.member_id).shown_name if record.member(booking.member_id)
                         else "Former member",
                         "count": item.taken[booking.member_id]}
                        for booking in trip.going if item.taken.get(booking.member_id)]
                entries.append(entry)
            return {"kit": entries}

    def take(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            asker = self.office._who(places, caller)
            member, for_someone_else = self.office._member_acted_for(asker, body)
            trip = self.office._trip(trip_id)
            name = body.get("name", MISSING)
            if not isinstance(name, str):
                raise bad_request("Please give the name of the kit.", "kit_name_bad")
            count = body.get("count", MISSING)
            if isinstance(count, bool) or not isinstance(count, int) or count < 0:
                raise bad_request("The count must be a whole number of 0 or more.", "kit_count_bad")
            item = trip.kit_item(name)
            if item is None:
                raise not_found("kit item")
            with self.office._refusal_logged(places, asker, "changed a member's kit", member=member, trip=trip):
                if not trip.is_open(places.now):
                    raise Refusal(409, "This trip is cancelled or has started, so its kit cannot change hands.",
                                  "trip_closed")
                booking = trip.booking_of(member.id)
                if booking is None or booking not in trip.going:
                    who = "Someone" if for_someone_else else "You"
                    raise Refusal(409, f"{who} must be going on the trip to have kit.", "not_going")
                if count > booking.seats:
                    raise Refusal(409, "One person may have one of each item, or two with a guest.", "kit_limit")
                if count - item.taken.get(member.id, 0) > item.free:
                    raise Refusal(409, f"There are not that many {item.name} free.", "kit_short")
                begun = self.office._begin(places)
                if count:
                    item.taken[member.id] = count
                else:
                    item.taken.pop(member.id, None)
            self.office._log_if_changed(places, begun, asker, "changed a member's kit", member=member, trip=trip)
            return {"name": item.name, "count": item.count, "free": item.free, "mine": count}


def kit_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    desk = KitDesk(office)
    return [("GET", r"/trips/(\d+)/kit", lambda caller, body, query, trip_id: desk.show(caller, trip_id)),
            ("POST", r"/trips/(\d+)/kit/take", lambda caller, body, query, trip_id: desk.take(caller, trip_id, body))]
