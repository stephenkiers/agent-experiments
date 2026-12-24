"""Calls about rooms on a trip: setting rooms, asking for bunkmates, pinning, groups, the view.

Each call runs as one piece of the office's work, so the plan is settled and saved before the reply.
The rules themselves are in `cabins.py`; nothing here decides who sleeps where.
"""

from __future__ import annotations

from .cabin_records import Hut, Room
from .cabins import hut_of
from .money import BadAmount, parse_amount
from .office import Caller, ClubOffice
from .refusals import Refusal, bad_request


class CabinDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def set_rooms(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            hut_of(trip).rooms = _read_rooms(body)
            self.office._log(places, organiser, "set the rooms of a trip", trip=trip)
            return {}

    def ask_for_bunkmates(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            member = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            hut = hut_of(trip)
            if "with" in body:
                hut.requests[member.id] = self._addresses(body["with"], member.email)
            if "accessible" in body:
                if not isinstance(body["accessible"], bool):
                    raise bad_request("Accessible must be true or false.", "accessible_bad")
                if body["accessible"] and member.id not in hut.needs:
                    hut.needs.append(member.id)
                if not body["accessible"] and member.id in hut.needs:
                    hut.needs.remove(member.id)
            return {}

    def _addresses(self, given: object, own_address: str) -> list[str]:
        """Addresses are kept as written, whether or not they belong to a member (privacy)."""
        if not isinstance(given, list) or any(not isinstance(item, str) for item in given):
            raise bad_request("Bunkmates must be a list of email addresses.", "with_bad")
        wanted = [item.strip().lower() for item in given if item.strip()]
        wanted = [item for item in dict.fromkeys(wanted) if item != own_address.lower()]
        if len(wanted) > self.office.settings.max_bunkmates:
            raise bad_request(f"You can ask for at most {self.office.settings.max_bunkmates} bunkmates.",
                              "too_many_bunkmates")
        return wanted

    def place(self, caller: Caller, trip_id: int, body: dict) -> dict:
        """An organiser puts a member in a room (`room` a name) or lets go of them (`room` null)."""
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            hut = hut_of(trip)
            member_id = body.get("member_id")
            if isinstance(member_id, bool) or not isinstance(member_id, int) or not trip.is_going(member_id):
                raise Refusal(409, "Only someone with a place on the trip can be put in a room.", "not_going")
            name = body.get("room")
            if name is None:
                hut.pins.pop(member_id, None)
                return {}
            room = hut.room(name) if isinstance(name, str) else None
            if room is None:
                raise bad_request("There is no room with that name on this trip.", "room_unknown")
            order = {booking.member_id: place for place, booking in enumerate(trip.going)}
            seats = {booking.member_id: booking.seats for booking in trip.going}
            together = [m for m in next((g for g in hut.groups if member_id in g), [member_id]) if m in seats]
            if any(hut.pins.get(m) not in (None, room.name) for m in together if m != member_id):
                raise Refusal(409, "Someone who must stay with them is placed in another room.", "group_pinned")
            others = [m for m in hut.occupants(room.name, order) if m not in together]
            if sum(seats[m] for m in others) + sum(seats[m] for m in together) > room.beds:
                raise Refusal(409, "That room is full.", "room_full")
            hut.pins[member_id] = room.name
            self.office._log(places, organiser, "put a member in a room", trip=trip)
            return {}

    def keep_together(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            ids = body.get("member_ids")
            if (not isinstance(ids, list) or len(set(ids)) < 2
                    or any(isinstance(i, bool) or not isinstance(i, int) for i in ids)
                    or any(self.office.record.member(i) is None for i in ids)):
                raise bad_request("Give two or more members to keep together.", "member_ids_bad")
            hut = hut_of(trip)
            ids = list(dict.fromkeys(ids))
            merged = set(ids).union(*[set(g) for g in hut.groups if set(g) & set(ids)])
            hut.groups = [g for g in hut.groups if not set(g) & set(ids)] + [sorted(merged)]
            self.office._log(places, organiser, "kept members together", trip=trip)
            return {}

    def charge(self, caller: Caller, trip_id: int, body: dict) -> dict:
        """Record a bed cost for each person going who sleeps in a room with a price."""
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            payer_id = body.get("paid_by")
            payer = None
            if not isinstance(payer_id, bool) and isinstance(payer_id, int):
                payer = self.office.record.member(payer_id)
            if payer is None or not payer.active:
                raise bad_request("Please say who paid for the beds, by member number.", "paid_by_bad")
            hut = hut_of(trip)
            bills = []
            for booking in trip.going:
                room = hut.room(hut.assigned.get(booking.member_id, ""))
                if room is not None and room.price_pence:
                    bills.append((booking.member_id, room.name, room.price_pence * booking.seats))
            ids = self.office._budget(places).charge_beds(trip, organiser, payer, bills, hut.charged)
            hut.charged = list(ids)
            return {"cost_ids": ids}

    def hold(self, caller: Caller, trip_id: int, held: bool) -> dict:
        """Keep the plan to ourselves (no mail, nothing shown to members), or let it out."""
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            hut = hut_of(trip)
            if hut.held != held:
                hut.held = held
                self.office._log(places, organiser, "held the rooms of a trip" if held
                                 else "released the rooms of a trip", trip=trip)
            return {}

    @staticmethod
    def _guest_of(trip, member_id: int) -> str | None:
        booking = trip.booking_of(member_id)
        return booking.guest_name if booking else None

    def show(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            hut = trip.hut or Hut()
            record = self.office.record
            order = {booking.member_id: place for place, booking in enumerate(trip.going)}
            if viewer.organiser:
                return {
                    "held": hut.held,
                    "rooms": [{**room.to_dict(), "occupants": [
                        {"member_id": m, "name": record.member(m).name, "phone": record.member(m).phone,
                         "pinned": hut.pins.get(m) == room.name,
                         "guest_name": self._guest_of(trip, m)}
                        for m in hut.occupants(room.name, order)]} for room in hut.rooms],
                    "unplaced": [{"member_id": b.member_id, "name": record.member(b.member_id).name}
                                 for b in trip.going if b.member_id not in hut.assigned],
                }
            return self.member_view(trip, viewer)

    def member_view(self, trip, viewer) -> dict:
        """What a member sees of the rooms: their own room, their mates and the price of their bed."""
        hut = trip.hut or Hut()
        record = self.office.record
        order = {booking.member_id: place for place, booking in enumerate(trip.going)}
        if hut.held:
            return {"room": None, "mates": [], "held": True, "bed_price_pence": None}
        room = hut.assigned.get(viewer.id)
        mates = [{"name": record.member(m).short_name} for m in hut.occupants(room, order)
                 if m != viewer.id] if room else []
        mine = hut.room(room) if room else None
        return {"room": room, "mates": mates, "held": False,
                "bed_price_pence": mine.price_pence if mine else None}


def _read_price(given: object) -> int | None:
    if given is None:
        return None
    try:
        pence = parse_amount(given, True)
    except BadAmount as problem:
        raise bad_request(str(problem), "room_price_bad")
    if pence < 1:
        raise bad_request("The price of a bed must be more than nothing, or null for no price.", "room_price_bad")
    return pence


def _read_rooms(body: dict) -> list[Room]:
    given = body.get("rooms")
    if not isinstance(given, list):
        raise bad_request("Give the rooms as a list.", "rooms_bad")
    rooms = []
    for item in given:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not item["name"].strip():
            raise bad_request("Every room needs a name.", "room_name_bad")
        beds, accessible = item.get("beds"), item.get("accessible", False)
        price = _read_price(item.get("price"))
        if isinstance(beds, bool) or not isinstance(beds, int) or beds < 1 or not isinstance(accessible, bool):
            raise bad_request("Every room needs a whole number of beds, one or more.", "room_beds_bad")
        rooms.append(Room(item["name"].strip(), beds, accessible, price))
    if len({room.name for room in rooms}) != len(rooms):
        raise bad_request("Two rooms have the same name.", "room_name_repeated")
    return rooms


def cabin_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    desk = CabinDesk(office)
    return [
        ("PUT", r"/trips/(\d+)/rooms", lambda caller, body, query, trip_id: desk.set_rooms(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/bunkmates",
         lambda caller, body, query, trip_id: desk.ask_for_bunkmates(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/cabins/place", lambda caller, body, query, trip_id: desk.place(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/cabins/together",
         lambda caller, body, query, trip_id: desk.keep_together(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/cabins/hold", lambda caller, body, query, trip_id: desk.hold(caller, trip_id, True)),
        ("POST", r"/trips/(\d+)/cabins/release", lambda caller, body, query, trip_id: desk.hold(caller, trip_id, False)),
        ("POST", r"/trips/(\d+)/cabins/charge", lambda caller, body, query, trip_id: desk.charge(caller, trip_id, body)),
        ("GET", r"/trips/(\d+)/cabins", lambda caller, body, query, trip_id: desk.show(caller, trip_id)),
    ]
