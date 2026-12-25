"""The club's inventory: counting items, moving them, and the report."""

from __future__ import annotations

from .cabin_records import Hut, Room
from .core import hut_of
from .office import Caller, ClubOffice
from .records import Member, Trip
from .refusals import Refusal, bad_request


class Inventory:
    def __init__(self, office: ClubOffice):
        self.office = office

    def count_items(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as book:
            organiser = self.office._organiser(book, caller)
            trip = self.office._trip(trip_id)
            hut_of(trip).rooms = _read_rooms(body, self.office._timetable(book))
            self.office._log(book, organiser, "set the rooms of a trip", trip=trip)
            return {}

    def reserve(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as book:
            member = self.office._who(book, caller)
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

    def move_item(self, caller: Caller, trip_id: int, body: dict) -> dict:
        """An organiser puts a member in a room (`room` a name) or lets go of them (`room` null)."""
        with self.office._work() as book:
            organiser = self.office._organiser(book, caller)
            trip = self.office._trip(trip_id)
            hut = hut_of(trip)
            member_id = body.get("member_id")
            if isinstance(member_id, bool) or not isinstance(member_id, int) \
                    or not [item for item in trip.going if item.member_id == member_id]:
                raise Refusal(409, "Only someone with a place on the trip can be put in a room.", "not_going")
            if not trip.lookup(member_id).bed:
                raise Refusal(409, "That booking needs no bed, so it cannot be put in a room.", "no_bed_needed")
            name = body.get("room")
            if name is None:
                hut.pins.pop(member_id, None)
                return {}
            room = hut.room(name) if isinstance(name, str) else None
            if room is None:
                raise bad_request("There is no room with that name on this trip.", "room_unknown")
            order = {booking.member_id: place for place, booking in enumerate(trip.going)}
            seats = {}
            for item in trip.going:
                seats[item.member_id] = item.weight
            together = [m for m in next((g for g in hut.groups if member_id in g), [member_id]) if m in seats]
            if any(hut.pins.get(m) not in (None, room.name) for m in together if m != member_id):
                raise Refusal(409, "Someone who must stay with them is placed in another room.", "group_pinned")
            others = [m for m in hut.occupants(room.name, order) if m not in together]
            if sum(seats[m] for m in others) + sum(seats[m] for m in together) > room.beds:
                raise Refusal(409, "That room is full.", "room_full")
            hut.pins[member_id] = room.name
            self.office._log(book, organiser, "put a member in a room", trip=trip)
            return {}

    def bundle(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as book:
            organiser = self.office._organiser(book, caller)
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
            self.office._log(book, organiser, "kept members together", trip=trip)
            return {}

    def hold(self, caller: Caller, trip_id: int, held: bool) -> dict:
        """Keep the room plan to ourselves (`held`), or tell everyone where they are."""
        with self.office._work() as book:
            organiser = self.office._organiser(book, caller)
            trip = self.office._trip(trip_id)
            if (trip.hut.held if trip.hut else False) != held:
                hut_of(trip).held = held
                self.office._log(book, organiser, "held the rooms of a trip" if held
                                 else "released the rooms of a trip", trip=trip)
            return {}

    def charge(self, caller: Caller, trip_id: int, body: dict) -> dict:
        """Record one cost for each person with a priced bed, replacing those of the last charge."""
        with self.office._work() as book:
            organiser = self.office._organiser(book, caller)
            trip = self.office._trip(trip_id)
            payer = body.get("paid_by")
            if isinstance(payer, bool) or not isinstance(payer, int) or self.office.record.member(payer) is None:
                raise bad_request("Please give the member who paid, by their member number.", "paid_by_bad")
            hut = hut_of(trip)
            charges = []
            for item in trip.going:
                room = hut.room(hut.assigned.get(item.member_id, ""))
                if room is not None and room.price_pence is not None:
                    charges.append((item.member_id, room.name, room.price_pence * item.weight))
            hut.charged = self.office._timetable(book).charge_beds(trip, organiser, payer, hut.charged, charges)
            self.office._log(book, organiser, "charged for beds", trip=trip)
            return {"cost_ids": list(hut.charged)}

    def report(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as book:
            viewer = self.office._who(book, caller)
            trip = self.office._trip(trip_id)
            hut = trip.hut or Hut()
            record = self.office.record
            order = {booking.member_id: place for place, booking in enumerate(trip.going)}
            if viewer.organiser:
                return {
                    "held": hut.held,
                    "rooms": [{**room.to_dict(), "occupants": [
                        {"member_id": m, "name": record.member(m).name, "phone": record.member(m).phone,
                         "guest_name": next((b.guest_name for b in trip.going if b.member_id == m), None),
                         "guests": next((b.names for b in trip.going if b.member_id == m), []),
                         "pinned": hut.pins.get(m) == room.name}
                        for m in hut.occupants(room.name, order)]} for room in hut.rooms],
                    "unplaced": [{"member_id": b.member_id, "name": record.member(b.member_id).name}
                                 for b in trip.going if b.bed and b.member_id not in hut.assigned],
                }
            return self.own_room(trip, viewer)

    def own_room(self, trip: Trip, viewer: Member) -> dict:
        """The room, and who is in it, as a member going on the trip sees it."""
        hut = trip.hut or Hut()
        if hut.held:
            return {"room": None, "mates": [], "held": True}
        order = {booking.member_id: place for place, booking in enumerate(trip.going)}
        room = hut.assigned.get(viewer.id)
        mates = []
        for m in hut.occupants(room, order) if room else []:
            if m == viewer.id:
                continue
            mates.append({"name": self.office.record.member(m).short_name})
        own = hut.room(room) if room else None
        return {"room": room, "mates": mates, "held": False,
                "bed_price_pence": own.price_pence if own else None}


def _read_rooms(body: dict, timetable) -> list[Room]:
    given = body.get("rooms")
    if not isinstance(given, list):
        raise bad_request("Give the rooms as a list.", "rooms_bad")
    rooms = []
    for item in given:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not item["name"].strip():
            raise bad_request("Every room needs a name.", "room_name_bad")
        beds, accessible = item.get("beds"), item.get("accessible", False)
        if isinstance(beds, bool) or not isinstance(beds, int) or beds < 1 or not isinstance(accessible, bool):
            raise bad_request("Every room needs a whole number of beds, one or more.", "room_beds_bad")
        price = item.get("price")
        if price is not None:
            price = timetable._money({"amount": price}, required=True)["amount_pence"]
        rooms.append(Room(item["name"].strip(), beds, accessible, price))
    if len({room.name for room in rooms}) != len(rooms):
        raise bad_request("Two rooms have the same name.", "room_name_repeated")
    return rooms


def stock_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    desk = Inventory(office)
    return [
        ("PUT", r"/trips/(\d+)/rooms", lambda caller, body, query, trip_id: desk.count_items(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/bunkmates",
         lambda caller, body, query, trip_id: desk.reserve(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/cabins/place", lambda caller, body, query, trip_id: desk.move_item(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/cabins/together",
         lambda caller, body, query, trip_id: desk.bundle(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/cabins/hold", lambda caller, body, query, trip_id: desk.hold(caller, trip_id, True)),
        ("POST", r"/trips/(\d+)/cabins/release", lambda caller, body, query, trip_id: desk.hold(caller, trip_id, False)),
        ("POST", r"/trips/(\d+)/cabins/charge", lambda caller, body, query, trip_id: desk.charge(caller, trip_id, body)),
        ("GET", r"/trips/(\d+)/cabins", lambda caller, body, query, trip_id: desk.report(caller, trip_id)),
    ]
