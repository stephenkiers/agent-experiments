"""Calls about rooms on a trip: setting rooms, asking for bunkmates, pinning, groups, the view.

Each call runs as one piece of the office's work, so the plan is settled and saved before the reply.
The rules themselves are in `cabins.py`; nothing here decides who sleeps where.
"""

from __future__ import annotations

from datetime import timezone

from .records import Hut, Room
from .room_mail import existing_hut
from .office import Caller, ClubOffice
from .records import BadAmount, Cost, Ledger, Refusal, bad_request, parse_pounds


class CabinDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def set_rooms(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            rooms = _merge_rooms(body)
            if trip.hut is None:
                trip.hut = Hut()
            trip.hut.rooms = rooms
            self.office._log(places, organiser, "set the rooms of a trip", trip=trip)
            return {}

    def ask_for_bunkmates(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            member = self.office._member_or_guest(places, caller)
            trip = self.office._trip(trip_id)
            hut = trip.hut = trip.hut or Hut()
            if "with" in body:
                given = body["with"]
                if not isinstance(given, list) or any(not isinstance(item, str) for item in given):
                    raise bad_request("Bunkmates must be a list of email addresses.", "with_bad")
                wanted = [item.strip().lower() for item in given if item.strip()]
                wanted = [item for item in dict.fromkeys(wanted) if item != member.email.lower()]
                if len(wanted) > self.office.settings.max_bunkmates:
                    raise bad_request(f"You can ask for at most {self.office.settings.max_bunkmates} bunkmates.",
                                      "too_many_bunkmates")
                hut.requests[member.id] = wanted
            if "accessible" in body:
                if not isinstance(body["accessible"], bool):
                    raise Refusal(400, "Accessible must be true or false.", "accessible_bad")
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
            if not trip.hut:
                trip.hut = Hut()
            hut = trip.hut
            member_id = body.get("member_id")
            if (isinstance(member_id, bool) or not isinstance(member_id, int)
                    or not any(b.member_id == member_id for b in trip.going)):
                raise Refusal(409, "Only someone with a place on the trip can be put in a room.", "not_going")
            name = body.get("room")
            if name is None:
                hut.pins.pop(member_id, None)
                return {}
            room = hut.room(name) if isinstance(name, str) else None
            if room is None:
                raise Refusal(400, "There is no room with that name on this trip.", "room_unknown")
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
            hut = existing_hut(trip)  # created here if the trip has no rooms yet
            ids = list(dict.fromkeys(ids))
            merged = set(ids).union(*[set(g) for g in hut.groups if set(g) & set(ids)])
            hut.groups = [g for g in hut.groups if not set(g) & set(ids)] + [sorted(merged)]
            self.office._log(places, organiser, "kept members together", trip=trip)
            return {}

    def hold(self, caller: Caller, trip_id: int, held: bool) -> dict:
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            hut = existing_hut(trip)
            if hut.held != held:
                hut.held = held
                self.office._log(places, organiser, "held the rooms of a trip" if held
                                 else "released the rooms of a trip", trip=trip)
            return {}

    def charge(self, caller: Caller, trip_id: int, body: dict) -> dict:
        """One cost per person going in a room with a price, replacing those of the last charge."""
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            given = body.get("paid_by")
            payer = None if isinstance(given, bool) or not isinstance(given, int) else self.office.record.member(given)
            if payer is None or not payer.active:
                raise bad_request("Give the member number of who paid.", "paid_by_bad")
            budget = self.office._budget(places)
            ledger = budget._ledger(trip, create=True)
            budget._refuse_if_settled(ledger)
            hut = trip.hut or Hut()
            for cost_id in ledger.bed_costs:
                old = ledger.cost(cost_id)
                if old is not None:
                    ledger.costs.remove(old)
                    budget._note(ledger, organiser, "deleted", old.id, old, None)
            ledger.bed_costs = []
            at = places.now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            for booking in trip.going:
                room = hut.room(hut.assigned.get(booking.member_id, ""))
                if room is None or room.price is None:
                    continue
                cost = Cost(ledger.next_cost_id, f"Bed in {room.name}", room.price * booking.seats, payer.id,
                            organiser.id, at, split=[{"member_id": booking.member_id, "percent": 100}])
                ledger.next_cost_id += 1
                ledger.costs.append(cost)
                ledger.bed_costs.append(cost.id)
                budget._note(ledger, organiser, "added", cost.id, None, cost)
            self.office._log(places, organiser, "charged for beds", trip=trip)
            return {"cost_ids": list(ledger.bed_costs)}

    def show(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            viewer = self.office._member_or_guest(places, caller)
            trip = self.office._trip(trip_id)
            hut = trip.hut or Hut()
            record = self.office.record
            order = {booking.member_id: place for place, booking in enumerate(trip.going)}
            if viewer.organiser:
                guests = {b.member_id: b.guest_name for b in trip.going}
                return {
                    "rooms": [{**{k: v for k, v in room.to_dict().items() if k != "price"}, "price_pence": room.price, "occupants": [
                        {"member_id": m, "name": record.member(m).name, "phone": record.member(m).phone,
                         "pinned": hut.pins.get(m) == room.name,
                         "guest_name": guests.get(m)}
                        for m in hut.occupants(room.name, order)]} for room in hut.rooms],
                    "unplaced": [{"member_id": b.member_id, "name": record.member(b.member_id).name}
                                 for b in trip.going if b.member_id not in hut.assigned],
                    "held": hut.held,
                }
            return self.member_view(viewer, trip)

    def member_view(self, viewer, trip) -> dict:
        """Room and mates as a member sees them (also used by the trip pack)."""
        hut = trip.hut or Hut()
        record = self.office.record
        order = {booking.member_id: place for place, booking in enumerate(trip.going)}
        if hut.held:
            return {"room": None, "mates": [], "held": True, "bed_price_pence": None}
        room = hut.assigned.get(viewer.id)
        mates = []
        for m in (hut.occupants(room, order) if room else []):
            if m == viewer.id:
                continue
            parts = record.member(m).name.split()
            mates.append({"name": parts[0] + " " + parts[-1][:1] + "." if len(parts) > 1
                          else record.member(m).name.strip()})
        bed = hut.room(room) if room else None
        return {"room": room, "mates": mates, "held": False,
                "bed_price_pence": bed.price if bed else None}


def room_price(item: dict) -> int | None:
    """Pence for a bed from a room's `price` (typed as a cost amount), or None when it has none."""
    if item.get("price") is None:
        return None
    try:
        price = parse_pounds(item["price"])
    except BadAmount as problem:
        raise bad_request(str(problem), "room_price_bad")
    if price < 1:
        raise bad_request("A bed price must be more than nothing.", "room_price_bad")
    return price


def _merge_rooms(body: dict) -> list[Room]:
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
        rooms.append(Room(item["name"].strip(), beds, accessible, room_price(item)))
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
        ("POST", r"/trips/(\d+)/cabins/release",
         lambda caller, body, query, trip_id: desk.hold(caller, trip_id, False)),
        ("POST", r"/trips/(\d+)/cabins/charge",
         lambda caller, body, query, trip_id: desk.charge(caller, trip_id, body)),
        ("GET", r"/trips/(\d+)/cabins", lambda caller, body, query, trip_id: desk.show(caller, trip_id)),
    ]
