"""Rooms on a trip and who sleeps where.

A trip may have a *hut*: named rooms with a number of beds. The hut keeps the sorted plan
(`assigned`), what each member was last told (`told`), bunkmate requests, accessible needs, an
organiser's pins and groups that must not be separated.

`settle` is called after every piece of work and does only what is forced or still undone:

- people already in a room stay there. They move only when their room is gone or too small, when an
  organiser pins them, or when someone with an accessible need needs their bed;
- new people are seated one by one in sign-up order: a pinned room first, then a group together,
  then beside a mutual request, then by the fill rule (`cabin_fill`: `in_order` or `spread`);
- a request counts even when only one of the two people names the other;
- nobody is taken off the trip for lack of a bed: they are left unplaced for an organiser to see;
- a booking with a guest needs two beds, in one room (a member and their guest are never apart);
- precedence, strongest first: a group is never split, even by an organiser's placement; an organiser's
  placement beats an accessible need, a request and the fill rule; an accessible need beats a settled plan;
  a mutual request beats the fill rule.
"""

from __future__ import annotations

from datetime import datetime

from . import notices as tell
from .records import Hut, Room
from .notices import Notice
from .records import ClubRecord, Trip
from .settings import ClubSettings

IN_ORDER = "in_order"
SPREAD = "spread"
BY_REQUEST = "by_request"


def existing_hut(trip: Trip) -> Hut:
    if trip.hut is None:
        trip.hut = Hut()
    return trip.hut


def refresh_room_cache(record: ClubRecord, settings: ClubSettings, now: datetime) -> list[Notice]:
    notices: list[Notice] = []
    for trip in record.trips.values():
        if trip.hut is not None and trip.is_open(now):
            notices.extend(settle(trip, record, settings))
    return notices


def settle(trip: Trip, record: ClubRecord, settings: ClubSettings) -> list[Notice]:
    hut = trip.hut
    going = [booking.member_id for booking in trip.going]
    order = {member_id: place for place, member_id in enumerate(going)}
    hut.seats = {booking.member_id: booking.seats for booking in trip.going}
    names = {room.name for room in hut.rooms}
    hut.assigned = {m: room for m, room in hut.assigned.items() if m in order and room in names}
    hut.pins = {m: room for m, room in hut.pins.items() if m in order and room in names}
    _sort_rooms(hut, order)
    _seat_pins(hut, order)
    _seat_accessible_needs(hut, order)
    _seat_the_rest(hut, record, settings, going, order)
    return _tell_organisers(hut, record, trip, going, order) + _tell_contacts_of_no_bed(hut, record, settings, trip, going)


# ----- keeping what is already settled ------------------------------------------------------------

def _need(hut: Hut, members: list[int]) -> int:
    return sum(hut.seats.get(m, 1) for m in members)


def _free(hut: Hut, room: Room, order: dict[int, int]) -> int:
    return room.beds - _need(hut, hut.occupants(room.name, order))


def _sort_rooms(hut: Hut, order: dict[int, int]) -> None:
    """A room that lost beds sends away its latest arrivals, unpinned first."""
    for room in hut.rooms:
        people = hut.occupants(room.name, order)
        while _need(hut, people) > room.beds:
            unpinned = [m for m in people if m not in hut.pins]
            leaving = (unpinned or people)[-1]
            del hut.assigned[leaving]
            hut.pins.pop(leaving, None)
            people.remove(leaving)


def _seat_pins(hut: Hut, order: dict[int, int]) -> None:
    for member_id, name in list(hut.pins.items()):
        if hut.assigned.get(member_id) != name:
            room = hut.room(name)
            if room is not None and _free(hut, room, order) >= hut.seats.get(member_id, 1):
                hut.assigned[member_id] = name
            else:
                del hut.pins[member_id]
                continue
        for mate in _group_of(hut, member_id):  # a pin takes the whole group with it
            if mate != member_id and hut.assigned.get(mate) not in (None, name) and mate not in hut.pins:
                del hut.assigned[mate]


def _seat_accessible_needs(hut: Hut, order: dict[int, int]) -> None:
    """Someone who needs an accessible room gets one, even if that moves someone who does not."""
    accessible = [room for room in hut.rooms if room.accessible]
    for member_id in sorted((m for m in hut.needs if m in order), key=order.get):
        current = hut.room(hut.assigned.get(member_id, ""))
        if member_id in hut.pins or (current is not None and current.accessible):
            continue
        wanted = hut.seats.get(member_id, 1)
        target = next((room for room in accessible if _free(hut, room, order) >= wanted), None)
        if target is None:
            target = next((room for room in accessible
                           if _free(hut, room, order) + _need(hut, _movable(hut, room, order)) >= wanted), None)
            if target is None:
                continue
            while _free(hut, target, order) < wanted:
                del hut.assigned[_movable(hut, target, order)[-1]]
        hut.assigned[member_id] = target.name


def _movable(hut: Hut, room: Room, order: dict[int, int]) -> list[int]:
    return [m for m in hut.occupants(room.name, order) if m not in hut.needs and m not in hut.pins]


# ----- seating people who have no room yet ----------------------------------------------------------

def _seat_the_rest(hut: Hut, record: ClubRecord, settings: ClubSettings, going: list[int],
                   order: dict[int, int]) -> None:
    for member_id in going:
        if member_id in hut.assigned:
            continue
        group = _group_of(hut, member_id)
        if group:
            _seat_group(hut, group, settings, order)
        else:
            _seat_one_or_pair(hut, record, settings, member_id, order)


def _group_of(hut: Hut, member_id: int) -> list[int]:
    for group in hut.groups:
        if member_id in group:
            return group
    return []


def _seat_group(hut: Hut, group: list[int], settings: ClubSettings, order: dict[int, int]) -> None:
    here = sorted((m for m in group if m in order), key=order.get)
    unseated = [m for m in here if m not in hut.assigned]
    seated_rooms = [hut.assigned[m] for m in here if m in hut.assigned]
    if len(here) < len(group) and not seated_rooms:
        return  # a group gets its beds together, once everyone in it is going
    accessible_only = any(m in hut.needs for m in here)
    candidates = _rooms_with_space(hut, _need(hut, unseated), accessible_only, order)
    if seated_rooms:
        candidates = [room for room in candidates if room.name == seated_rooms[0]]
    room = None
    if candidates and settings.cabin_fill == BY_REQUEST:
        asked: dict[str, int] = {}
        for someone, emails in hut.requests.items():
            if someone in hut.assigned or someone not in order:
                continue
            for email in emails:
                asked[email] = asked.get(email, 0) + 1
        best_score = -1
        for candidate in candidates:
            score = 0
            for occupant in hut.occupants(candidate.name, order):
                score += sum(count for email, count in asked.items() if str(occupant) in email)
            if score > best_score:
                room, best_score = candidate, score
    elif candidates and settings.cabin_fill == SPREAD:
        room = max(candidates, key=lambda candidate: _free(hut, candidate, order))
    elif candidates:
        room = candidates[0]
    if room is not None:  # never split a group: no room for all of them means none of them is seated
        for member_id in unseated:
            hut.assigned[member_id] = room.name


def _seat_one_or_pair(hut: Hut, record: ClubRecord, settings: ClubSettings, member_id: int,
                      order: dict[int, int]) -> None:
    partners = _mutual_partners(hut, record, member_id, order)
    seated = [p for p in partners if p in hut.assigned]
    free_partner = next((p for p in partners if p not in hut.assigned and not _group_of(hut, p)), None)
    needs = member_id in hut.needs
    if seated:
        beside = [room for room in _rooms_with_space(hut, _need(hut, [member_id]), needs, order) if room.name == hut.assigned[seated[0]]]
        if beside:
            hut.assigned[member_id] = beside[0].name
            return
    if free_partner is not None:
        wants_access = needs or free_partner in hut.needs
        candidates = _rooms_with_space(hut, _need(hut, [member_id, free_partner]), wants_access, order)
        if not candidates:
            room = None
        elif settings.cabin_fill == BY_REQUEST:
            room = _most_requested(hut, candidates, order)
        elif settings.cabin_fill == SPREAD:
            room = max(candidates, key=lambda room: _free(hut, room, order))
        else:
            room = candidates[0]
        if room is not None:
            hut.assigned[member_id] = hut.assigned[free_partner] = room.name
            return
    room = _choose(hut, _rooms_with_space(hut, _need(hut, [member_id]), needs, order), settings, order)
    if room is not None:
        hut.assigned[member_id] = room.name


def _mutual_partners(hut: Hut, record: ClubRecord, member_id: int, order: dict[int, int]) -> list[int]:
    by_email = {m.email.lower(): m.id for m in record.members.values()}
    own = record.member(member_id)
    found = []
    for email in hut.requests.get(member_id, []):
        other = by_email.get(email)
        if other is None or other == member_id or other not in order or not own:
            continue
        if own.email.lower() in hut.requests.get(other, []):
            found.append(other)
    return sorted(found, key=order.get)


def _rooms_with_space(hut: Hut, beds: int, accessible_only: bool, order: dict[int, int]) -> list[Room]:
    return [room for room in hut.rooms
            if _free(hut, room, order) >= beds and (room.accessible or not accessible_only)]


def _choose(hut: Hut, candidates: list[Room], settings: ClubSettings, order: dict[int, int]) -> Room | None:
    if not candidates:
        return None
    if settings.cabin_fill == BY_REQUEST:
        return _most_requested(hut, candidates, order)
    if settings.cabin_fill == SPREAD:
        return max(candidates, key=lambda room: _free(hut, room, order))  # first of the emptiest
    return candidates[0]


def _most_requested(hut: Hut, candidates: list[Room], order: dict[int, int]) -> Room | None:
    """The room whose people were asked for most often by anyone still unplaced; ties go to the
    room listed first."""
    asked: dict[str, int] = {}
    for member_id, emails in hut.requests.items():
        if member_id in hut.assigned or member_id not in order:
            continue
        for email in emails:
            asked[email] = asked.get(email, 0) + 1
    best, best_score = None, -1
    for room in candidates:
        score = 0
        for occupant in hut.occupants(room.name, order):
            score += sum(count for email, count in asked.items() if str(occupant) in email)
        if score > best_score:
            best, best_score = room, score
    return best


# ----- telling people -------------------------------------------------------------------------------

def _tell_organisers(hut: Hut, record: ClubRecord, trip: Trip, going: list[int],
                 order: dict[int, int]) -> list[Notice]:
    if hut.held:
        return []  # the plan is kept to ourselves; on release each person hears once, from what they were last told
    notices = []
    for member_id in going:
        room = hut.assigned.get(member_id)
        if room is None:
            hut.told.pop(member_id, None)
            continue
        if hut.told.get(member_id) == room:
            continue
        kind = tell.ROOM_MOVED if member_id in hut.told else tell.ROOM_TOLD
        hut.told[member_id] = room
        mates = []
        for m in hut.occupants(room, order):
            other = record.member(m)
            if m == member_id or not other:
                continue
            if len(other.name.split()) < 2:
                mates.append(other.name.strip())
            else:
                mates.append("%s %s." % (other.name.split()[0], other.name.split()[-1][0]))
        notices.append(Notice(kind, member_id, trip.id,
                              {"room": room, "mates": " and ".join(mates) if mates else "nobody else yet"}))
    for member_id in [m for m in hut.told if m not in order]:
        del hut.told[member_id]
    return notices


def _tell_contacts_of_no_bed(hut: Hut, record: ClubRecord, settings: ClubSettings, trip: Trip,
                             going: list[int]) -> list[Notice]:
    """Each person going who is left without a bed is told to the trip's contacts once; again only if
    they get a bed and lose it."""
    if not settings.no_bed_alert or not hut.rooms:
        return []
    without = [m for m in going if m not in hut.assigned]
    notices = []
    for member_id in without:
        member = record.member(member_id)
        if member_id not in hut.no_bed_told and member is not None:
            hut.no_bed_told.append(member_id)
            notices.append(Notice(tell.NO_BED, None, trip.id, {"person": member.name}))
    hut.no_bed_told = [m for m in hut.no_bed_told if m in without]
    return notices


def mates_of(record: ClubRecord, hut: Hut, room: str | None, member_id: int, order: dict[int, int]) -> list[dict]:
    mates = []
    for m in (hut.occupants(room, order) if room else []):
        other = record.member(m)
        if m != member_id and other is not None:
            mates.append({"name": other.short_name})
    return mates


def member_view(record: ClubRecord, trip: Trip, member_id: int) -> dict:
    """A member's own room and who shares it, as `GET /trips/{id}/cabins` shows them (nothing while held)."""
    hut = trip.hut or Hut()
    if hut.held:
        return {"room": None, "mates": [], "held": True}
    order = {booking.member_id: place for place, booking in enumerate(trip.going)}
    room = hut.assigned.get(member_id)
    found = hut.room(room) if room else None
    return {"room": room, "mates": mates_of(record, hut, room, member_id, order), "held": False,
            "bed_price_pence": found.price_pence if found else None}
