"""The club's rules for rooms: what members and organisers may ask, and when people are told.

The plan is a draft, re-sorted whenever anything changes, until it is announced: by itself
`cabin_announce_days` before the trip, or when an organiser says so. From then on it is settled, and
a member is mailed only when their own room changes.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from . import notices as tell
from .cabins import Room
from .membership import find_member_by_address, same_address
from .notices import Notice
from .places import TripPlaces
from .records import Member, Trip
from .refusals import Refusal, bad_request, not_found
from .sorting import arrange, merged_groups


# ----- sorting and telling ------------------------------------------------------------------------

def announce_time(trip: Trip, places: TripPlaces) -> datetime:
    settings = places.settings
    day = trip.starts_at.astimezone(settings.zone).date() - timedelta(days=settings.cabin_announce_days)
    local = datetime(day.year, day.month, day.day, settings.reminder_hour, tzinfo=settings.zone)
    return local.astimezone(trip.starts_at.tzinfo)


def sort_rooms(places: TripPlaces, trip: Trip) -> None:
    """Bring the plan up to date and tell whoever needs telling. Safe to repeat."""
    cabins = trip.cabins
    if trip.cancelled or not (cabins.rooms or cabins.plan or cabins.told):
        return
    going = {booking.member_id: booking.seats for booking in trip.going if _is_member(places, booking.member_id)}
    if cabins.rooms and places.now >= announce_time(trip, places):
        cabins.announced = True
    cabins.plan = arrange(cabins, going, mutual_requests(places, trip), places.settings.cabin_fill,
                          cabins.plan if cabins.announced else {})
    if cabins.announced:
        _tell_changes(places, trip, going)
    if not cabins.rooms:
        cabins.announced = False  # nothing left to be settled about


def _tell_changes(places: TripPlaces, trip: Trip, going: dict[int, int]) -> None:
    cabins = trip.cabins
    for member_id in [m for m in cabins.told if m not in going]:
        del cabins.told[member_id]  # off the trip: nothing to say about rooms
    for member_id in going:
        bed = cabins.plan.get(member_id)
        new = bed.room if bed else None
        old = cabins.told.get(member_id)
        if new == old:
            continue
        if new is None:
            del cabins.told[member_id]
            places.notices.append(Notice(tell.ROOM_LOST, member_id, trip.id, {"old_room": old}))
            continue
        cabins.told[member_id] = new
        kind = tell.ROOM if old is None else tell.ROOM_CHANGED
        mates = _in_words(mates_of(places, trip, member_id))
        places.notices.append(Notice(kind, member_id, trip.id,
                                     {"room": new, "old_room": old or "", "mates": mates}))


def mates_of(places: TripPlaces, trip: Trip, member_id: int) -> list[str]:
    """Everyone else in the member's room, guests too, as "Mary O."."""
    bed = trip.cabins.plan.get(member_id)
    if bed is None:
        return []
    names = []
    for booking in trip.going:
        other = trip.cabins.plan.get(booking.member_id)
        if other is None or other.room != bed.room or booking.member_id == member_id:
            continue
        names.append(places.record.member(booking.member_id).short_name)
        if booking.guest_name:
            names.append(Member(0, "", booking.guest_name, "", False).short_name)
    return names


def _in_words(names: list[str]) -> str:
    if not names:
        return "nobody else at the moment"
    return " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def mutual_requests(places: TripPlaces, trip: Trip) -> dict[int, set[int]]:
    asked = {}
    for member_id, addresses in trip.cabins.requests.items():
        found = (find_member_by_address(places.record, address) for address in addresses)
        asked[member_id] = {member.id for member in found if member and member.id != member_id}
    return {member_id: {other for other in others if member_id in asked.get(other, set())}
            for member_id, others in asked.items() if _is_member(places, member_id)}


def _is_member(places: TripPlaces, member_id: int) -> bool:
    member = places.record.member(member_id)
    return bool(member and member.active)


# ----- what members ask ---------------------------------------------------------------------------

def ask_to_share(places: TripPlaces, trip: Trip, member: Member, addresses: list[str] | None,
                 step_free: bool | None) -> None:
    """Keep a member's wishes. What is not sent stays as it was. Nothing is said about the addresses."""
    _refuse_if_cancelled(trip)
    if trip.has_started(places.now):
        raise Refusal(409, "This trip has already started, so rooms can no longer be asked for.", "trip_started")
    cabins = trip.cabins
    if addresses is not None:
        wanted = list(dict.fromkeys(same_address(address) for address in addresses if address.strip()))
        limit = places.settings.max_bunkmates
        if len(wanted) > limit:
            raise bad_request(f"You can name at most {limit} people to share with.", "too_many_bunkmates")
        cabins.requests[member.id] = wanted
        if not wanted:
            del cabins.requests[member.id]
    if step_free is True and member.id not in cabins.step_free:
        cabins.step_free.append(member.id)
    if step_free is False and member.id in cabins.step_free:
        cabins.step_free.remove(member.id)


# ----- what organisers do -------------------------------------------------------------------------

def set_rooms(trip: Trip, rooms: list[Room]) -> None:
    _refuse_if_cancelled(trip)
    cabins = trip.cabins
    cabins.rooms = rooms
    cabins.pins = {m: name for m, name in cabins.pins.items() if cabins.room(name)}


def place(places: TripPlaces, trip: Trip, member_id: int, room_name: str | None) -> None:
    """Pin a member to a room, or with no room lift the pin and leave them where they are."""
    _refuse_if_cancelled(trip)
    cabins = trip.cabins
    if room_name is None:
        cabins.pins.pop(member_id, None)
        return
    room = cabins.room(room_name)
    if room is None:
        raise not_found("room")
    booking = trip.booking_of(member_id)
    if booking is None or not trip.is_going(member_id) or not _is_member(places, member_id):
        raise Refusal(409, "Only someone with a place on the trip can be given a room.", "not_going")
    if cabins.beds_taken(room.name, leaving_out=member_id) + booking.seats > room.beds:
        raise Refusal(409, f"There is no space left in {room.name}.", "room_full")
    cabins.pins[member_id] = room.name


def keep_together(places: TripPlaces, trip: Trip, member_ids: list[int]) -> None:
    _refuse_if_cancelled(trip)
    if len(member_ids) < 2:
        raise bad_request("Please give at least two members to keep together.", "member_ids_too_few")
    if not all(_is_member(places, member_id) for member_id in member_ids):
        raise not_found("member")
    trip.cabins.together = merged_groups(trip.cabins.together + [member_ids])


def no_longer_together(trip: Trip, member_ids: list[int]) -> None:
    """Take these members out of their groups; a group left with one person is gone."""
    groups = ([m for m in group if m not in member_ids] for group in trip.cabins.together)
    trip.cabins.together = [group for group in groups if len(group) > 1]


def announce(trip: Trip) -> None:
    _refuse_if_cancelled(trip)
    if not trip.cabins.rooms:
        raise Refusal(409, "This trip has no rooms to announce yet.", "no_rooms")
    trip.cabins.announced = True


def _refuse_if_cancelled(trip: Trip) -> None:
    if trip.cancelled:
        raise Refusal(409, "This trip has been cancelled, so its rooms cannot be changed.", "trip_cancelled")
