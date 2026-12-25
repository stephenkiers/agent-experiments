"""Club kit to borrow on a trip: reading the list, taking and giving back, and who has what.

The rules for leaving a trip live with the places (`Trip.remove_booking` frees a leaver's kit,
or keeps it for 24 hours for somebody who dropped out: see kept.py).
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from . import notices as tell
from .checks import MISSING
from .clock import member_zone, write_time
from .money import BadAmount, parse_amount
from .notices import Notice
from .records import KitItem, Member, Trip, kit_key
from .refusals import Refusal, bad_request, not_found
from .trip_days import last_day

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
            item.taken, item.returned, item.lost = before.taken, before.returned, before.lost
    trip.kit = items


def _kept_text(trip: Trip, member_id: int) -> str | None:
    until = trip.kept_until(member_id)
    return write_time(until) if until is not None else None


def _going_then_kept(trip: Trip) -> list[int]:
    """Those going, then those for whom things are kept."""
    return [booking.member_id for booking in trip.going] + [m for m in trip.kept if not trip.is_going(m)]


def kit_lines(trip: Trip) -> list[dict]:
    return [{"name": item.name, "count": item.count, "free": item.free} for item in trip.kit]


def kit_sheet_line(trip: Trip) -> str:
    """The last line of the trip sheet; empty for a trip with no kit."""
    if not trip.kit:
        return ""
    def held(item: KitItem) -> int:  # what is only kept for somebody who dropped out is not counted
        return sum(count for member_id, count in item.taken.items() if trip.is_going(member_id))

    taken = [f"{item.name} {held(item)}" for item in trip.kit if held(item)]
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
                        {"member_id": member_id,
                         "name": record.member(member_id).shown_name if record.member(member_id)
                         else "Former member",
                         "count": item.taken[member_id],
                         "returned": item.returned.get(member_id, 0),
                         "lost": item.lost.get(member_id, 0),
                         "out": item.out(member_id) if trip.has_started(places.now) else 0,
                         "kept_until": _kept_text(trip, member_id)}
                        for member_id in _going_then_kept(trip) if item.taken.get(member_id)]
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
                    raise Refusal(409, "One person may have one of each item, or two with a guest."
                                  if booking.seats <= 2 else
                                  "Each person on a booking may have one of each item.", "kit_limit")
                if count - item.taken.get(member.id, 0) > item.free:
                    raise Refusal(409, f"There are not that many {item.name} free.", "kit_short")
                begun = self.office._begin(places)
                if count:
                    item.taken[member.id] = count
                else:
                    item.taken.pop(member.id, None)
            self.office._log_if_changed(places, begun, asker, "changed a member's kit", member=member, trip=trip)
            return {"name": item.name, "count": item.count, "free": item.free, "mine": count}

    # ----- what came back, and what did not ---------------------------------------------------------

    def _kit_subject(self, trip: Trip, body: dict, least: int) -> tuple[Member, KitItem, int]:
        """The member, the item and the count a request is about; 400 for what is badly given, 404 for what is not there."""
        member_id = body.get("member_id", MISSING)
        if isinstance(member_id, bool) or not isinstance(member_id, int):
            raise bad_request("Please give the member by their member number.", "member_id_bad")
        name = body.get("name", MISSING)
        if not isinstance(name, str):
            raise bad_request("Please give the name of the kit.", "kit_name_bad")
        count = body.get("count", MISSING)
        if isinstance(count, bool) or not isinstance(count, int) or count < least:
            raise bad_request(f"The count must be a whole number of {least} or more.", "kit_count_bad")
        return member_id, name, count

    def _refuse_if_not_under_way(self, trip: Trip, now: datetime) -> None:
        if trip.cancelled:
            raise Refusal(409, "This trip is cancelled, so no kit can be brought back or lost.", "trip_cancelled")
        if not trip.has_started(now):
            raise Refusal(409, "This trip has not started, so no kit can be brought back or lost yet.",
                          "trip_not_started")

    def returned(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            asker = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            if not (asker.organiser or trip.leader_id == asker.id):
                raise Refusal(403, "Only an organiser or the trip's leader can say what kit came back.",
                              "organiser_or_leader")
            member_id, name, count = self._kit_subject(trip, body, 0)
            member = self.office.record.member(member_id)
            if member is None:
                raise not_found("member")
            item = trip.kit_item(name)
            if item is None:
                raise not_found("kit item")
            with self.office._refusal_logged(places, asker, "recorded kit brought back", member=member, trip=trip):
                self._refuse_if_not_under_way(trip, places.now)
                if count + item.lost.get(member.id, 0) > item.taken.get(member.id, 0):
                    raise Refusal(409, f"{member.shown_name} does not have that many {item.name} to bring back.",
                                  "kit_too_many")
                begun = self.office._begin(places)
                if count:
                    item.returned[member.id] = count
                else:
                    item.returned.pop(member.id, None)
            self.office._log_if_changed(places, begun, asker, "recorded kit brought back", member=member, trip=trip)
            return {}

    def lost(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            asker = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            member_id, name, count = self._kit_subject(trip, body, 1)
            try:
                price = parse_amount(body.get("price", MISSING))
            except BadAmount as problem:
                raise bad_request(str(problem), "amount_bad")
            if price < 1:
                raise bad_request("The price must be more than nothing.", "amount_bad")
            paid_by = body.get("paid_by", MISSING)
            payer = None
            if isinstance(paid_by, int) and not isinstance(paid_by, bool):
                payer = self.office.record.member(paid_by)
            if payer is None or not payer.active:
                raise bad_request("Please give the member number of the person who paid, as paid_by.", "paid_by_bad")
            member = self.office.record.member(member_id)
            if member is None:
                raise not_found("member")
            item = trip.kit_item(name)
            if item is None:
                raise not_found("kit item")
            with self.office._refusal_logged(places, asker, "recorded kit lost", member=member, trip=trip):
                self._refuse_if_not_under_way(trip, places.now)
                budget = self.office._budget(places)
                budget._refuse_if_settled(budget._ledger(trip))
                if (item.returned.get(member.id, 0) + item.lost.get(member.id, 0) + count
                        > item.taken.get(member.id, 0)):
                    raise Refusal(409, f"{member.shown_name} does not have that many {item.name} to lose.",
                                  "kit_too_many")
                item.lost[member.id] = item.lost.get(member.id, 0) + count
                cost_id = budget.record_lost_kit(trip, asker, member, item.name, price * count, payer)
            self.office._log(places, asker, "recorded kit lost", member=member, trip=trip, newer=True)
            return {"cost_id": cost_id}

    def out(self, caller: Caller) -> dict:
        with self.office._work() as places:
            self.office._organiser(places, caller)
            record = places.record
            found = []
            for trip in sorted(record.trips.values(), key=lambda t: (t.starts_at, t.id)):
                if not trip.has_started(places.now):
                    continue
                for booking in trip.going:
                    member = record.member(booking.member_id)
                    for item in trip.kit:
                        if item.out(booking.member_id):
                            found.append({"trip_id": trip.id, "title": trip.title, "member_id": booking.member_id,
                                          "name": member.shown_name if member else "Former member",
                                          "item": item.name, "count": item.out(booking.member_id)})
            return {"out": found}


def kit_out_lines(trip: Trip, member_id: int) -> str:
    """`helmet: 2`, a line for each item the member still has out."""
    return "\n".join(f"{item.name}: {item.out(member_id)}" for item in trip.kit if item.out(member_id))


def kit_late_time(trip: Trip, record, settings, member_id: int) -> datetime | None:
    """When `kit_back_days` after the trip's last day are over, on the member's calendar."""
    if settings.kit_back_days is None:
        return None
    member = record.member(member_id)
    zone = member_zone(member.timezone if member else None, settings.zone)
    try:
        day = last_day(trip, zone) + timedelta(days=settings.kit_back_days + 1)
        return datetime(day.year, day.month, day.day, tzinfo=zone).astimezone(trip.starts_at.tzinfo)
    except (OverflowError, ValueError):
        return None


def send_kit_late_mails(places) -> None:
    """Once per member and trip, when the days are over: whoever has kit out then is written to."""
    if places.settings.kit_back_days is None:
        return
    record = places.record
    for trip in record.trips.values():
        if trip.cancelled or not trip.kit or not trip.has_started(places.now):
            continue
        for booking in list(trip.going):
            member_id = booking.member_id
            if member_id in trip.kit_late_told:
                continue
            due = kit_late_time(trip, record, places.settings, member_id)
            if due is None or places.now < due:
                continue
            trip.kit_late_told.append(member_id)
            lines = kit_out_lines(trip, member_id)
            member = record.member(member_id)
            if lines and member is not None and member.active:
                places.notices.append(Notice(tell.KIT_LATE, member_id, trip.id, {"kit_lines": lines}))


def kit_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    desk = KitDesk(office)
    return [("GET", r"/trips/(\d+)/kit", lambda caller, body, query, trip_id: desk.show(caller, trip_id)),
            ("POST", r"/trips/(\d+)/kit/take", lambda caller, body, query, trip_id: desk.take(caller, trip_id, body)),
            ("POST", r"/trips/(\d+)/kit/returned",
             lambda caller, body, query, trip_id: desk.returned(caller, trip_id, body)),
            ("POST", r"/trips/(\d+)/kit/lost", lambda caller, body, query, trip_id: desk.lost(caller, trip_id, body)),
            ("GET", r"/kit/out", lambda caller, body, query: desk.out(caller))]
