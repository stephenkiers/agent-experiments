"""What the club keeps: members, trips, bookings, offers, the organiser log and failed mail.

A *booking* is one member, with no guest or one named guest. A *place* is one seat: a booking with
a guest takes two. A member holds at most one booking per trip. A trip keeps its
bookings in two ordered lists: `going` and `waiting` (first come, first served).

A trip also keeps its room plan, its meals and shopping, and its costs. Diets are kept for the club.
Everything here is saved together and comes out in `GET /export`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from .clock import read_time, write_time

# The two kinds of offer for a free place nobody was given automatically.
HELD_FOR_ONE = "held"         # held for one waiting pair for a set time
FIRST_TO_ACCEPT = "open"      # last hours before the trip, everyone waiting is asked
TOLD_FIRST = "told"           # the first waiting was told


@dataclass
class Member:
    id: int
    email: str
    name: str
    phone: str
    organiser: bool
    active: bool = True

    @property
    def short_name(self) -> str:
        """'Mary O.' for 'Mary O'Brien'; a one-word name is shown whole."""
        words = self.name.split()
        if len(words) < 2:
            return self.name.strip()
        return f"{words[0]} {words[-1][0]}."

    def to_dict(self) -> dict:
        return {"id": self.id, "email": self.email, "name": self.name, "phone": self.phone,
                "organiser": self.organiser, "active": self.active}

    @classmethod
    def from_dict(cls, data: dict) -> Member:
        return cls(int(data["id"]), str(data["email"]), str(data["name"]), str(data.get("phone", "")),
                   bool(data["organiser"]), bool(data.get("active", True)))


@dataclass
class Booking:
    member_id: int
    guest_name: str | None = None
    seq: int = 0  # sign-up order on the trip; kept when the booking moves up the waiting list

    @property
    def seats(self) -> int:
        if self.guest_name:
            return 2
        return 1

    def to_dict(self) -> dict:
        return {"member_id": self.member_id, "guest_name": self.guest_name, "seq": self.seq}

    @classmethod
    def from_dict(cls, data: dict) -> Booking:
        return cls(int(data["member_id"]), data.get("guest_name") or None, int(data.get("seq", 0)))


@dataclass
class Offer:
    """A free place offered to people waiting.

    `sent_to` lists everyone who was mailed this offer, in order; they get a "place taken" mail
    when it goes. For a held offer, `holder` may accept until `expires_at`.
    """

    kind: str
    holder: int | None = None
    expires_at: datetime | None = None
    sent_to: list[int] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"kind": self.kind, "holder": self.holder,
                "expires_at": write_time(self.expires_at) if self.expires_at else None,
                "sent_to": list(self.sent_to)}

    @classmethod
    def from_dict(cls, data: dict) -> Offer:
        expires = data.get("expires_at")
        return cls(str(data["kind"]), data.get("holder"), read_time(expires) if expires else None,
                   [int(member_id) for member_id in data.get("sent_to", [])])


@dataclass
class Room:
    """A named space with a number of beds. `accessible` means no stairs (K9)."""

    name: str
    beds: int
    accessible: bool = False

    def to_dict(self) -> dict:
        return {"name": self.name, "beds": self.beds, "accessible": self.accessible}

    @classmethod
    def from_dict(cls, data: dict) -> Room:
        return cls(str(data["name"]), int(data["beds"]), bool(data.get("accessible", False)))


@dataclass
class Ingredient:
    item: str
    per_person: float
    unit: str  # g, ml or each
    allergens: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"item": self.item, "per_person": self.per_person, "unit": self.unit,
                "allergens": list(self.allergens)}

    @classmethod
    def from_dict(cls, data: dict) -> Ingredient:
        return cls(str(data["item"]), data["per_person"], str(data["unit"]),
                   [str(allergen) for allergen in data.get("allergens", [])])


@dataclass
class Meal:
    id: int
    name: str
    kind: str
    ingredients: list[Ingredient] = field(default_factory=list)
    variants: dict[str, list[Ingredient]] = field(default_factory=dict)  # diet -> what that diet eats
    cook: int | None = None
    shopper: int | None = None
    skips: list[int] = field(default_factory=list)          # member ids who are not eating this meal
    allergies_told: list[str] = field(default_factory=list)  # allergens the cook and contacts were mailed about

    def to_dict(self) -> dict:
        return {
            "id": self.id, "name": self.name, "kind": self.kind,
            "ingredients": [ingredient.to_dict() for ingredient in self.ingredients],
            "variants": {diet: [ingredient.to_dict() for ingredient in items]
                         for diet, items in self.variants.items()},
            "cook": self.cook, "shopper": self.shopper, "skips": list(self.skips),
            "allergies_told": list(self.allergies_told),
        }

    @classmethod
    def from_dict(cls, data: dict) -> Meal:
        return cls(
            id=int(data["id"]), name=str(data["name"]), kind=str(data["kind"]),
            ingredients=[Ingredient.from_dict(item) for item in data.get("ingredients", [])],
            variants={str(diet): [Ingredient.from_dict(item) for item in items]
                      for diet, items in data.get("variants", {}).items()},
            cook=data.get("cook"), shopper=data.get("shopper"),
            skips=[int(member_id) for member_id in data.get("skips", [])],
            allergies_told=[str(allergen) for allergen in data.get("allergies_told", [])],
        )


@dataclass
class Shopping:
    """What the shopping has been marked as bought (never shrinks) and the last quantities seen."""

    done: bool = False
    bought: dict[str, dict] = field(default_factory=dict)  # line key -> {"item", "unit", "quantity"}
    seen: dict[str, float] = field(default_factory=dict)   # line key -> quantity at the last look

    def to_dict(self) -> dict:
        return {"done": self.done, "bought": {key: dict(line) for key, line in self.bought.items()},
                "seen": dict(self.seen)}

    @classmethod
    def from_dict(cls, data: dict) -> Shopping:
        return cls(bool(data.get("done", False)), dict(data.get("bought", {})), dict(data.get("seen", {})))


@dataclass
class Cost:
    id: int
    description: str
    amount_pence: int
    paid_by: int
    recorded_by: int

    def to_dict(self) -> dict:
        return {"id": self.id, "description": self.description, "amount_pence": self.amount_pence,
                "paid_by": self.paid_by, "recorded_by": self.recorded_by}

    @classmethod
    def from_dict(cls, data: dict) -> Cost:
        return cls(int(data["id"]), str(data["description"]), int(data["amount_pence"]),
                   int(data["paid_by"]), int(data["recorded_by"]))


@dataclass
class Trip:
    id: int
    title: str
    starts_at: datetime
    places: int
    created_by: int
    contacts: list[int]
    cancelled: bool = False
    going: list[Booking] = field(default_factory=list)
    waiting: list[Booking] = field(default_factory=list)
    offer: Offer | None = None
    reminded: list[int] = field(default_factory=list)
    empty_place_alert_sent: bool = False
    reminder_round_done: bool = False
    # the room plan
    seq_counter: int = 0
    rooms: list[Room] = field(default_factory=list)
    beds: dict[int, str] = field(default_factory=dict)                  # member id -> room name, as planned
    room_told: dict[int, str] = field(default_factory=dict)             # member id -> room name last mailed
    pins: dict[int, str] = field(default_factory=dict)                  # member id -> room the organiser chose
    groups: list[list[int]] = field(default_factory=list)               # people kept together
    bunk_requests: dict[int, list[str]] = field(default_factory=dict)   # member id -> addresses named
    needs_access: list[int] = field(default_factory=list)               # member ids needing no stairs
    seats_seated: dict[int, int] = field(default_factory=dict)          # member id -> seats when the plan was last settled
    # meals and shopping
    meals: list[Meal] = field(default_factory=list)
    meal_counter: int = 0
    shopping: Shopping = field(default_factory=Shopping)
    # costs
    costs: list[Cost] = field(default_factory=list)
    cost_counter: int = 0
    cost_log: list[dict] = field(default_factory=list)
    late_leavers: list[Booking] = field(default_factory=list)  # dropped out inside the late window
    settled: bool = False
    settled_at: datetime | None = None

    def has_started(self, now: datetime) -> bool:
        return now >= self.starts_at

    def is_open(self, now: datetime) -> bool:
        """Open for sign-ups and changes to who is going: not cancelled, not started."""
        return not self.cancelled and not self.has_started(now)

    def places_taken(self) -> int:
        return sum(booking.seats for booking in self.going)

    def free_places(self) -> int:
        return max(0, self.places - self.places_taken())

    def booking_of(self, member_id: int) -> Booking | None:
        for booking in self.going + self.waiting:
            if booking.member_id == member_id:
                return booking
        return None

    def is_going(self, member_id: int) -> bool:
        return any(booking.member_id == member_id for booking in self.going)

    def waiting_position(self, member_id: int) -> int | None:
        for position, booking in enumerate(self.waiting, start=1):
            if booking.member_id == member_id:
                return position
        return None

    def remove_booking(self, booking: Booking) -> None:
        if booking in self.going:
            self.going.remove(booking)
        else:
            self.waiting.remove(booking)

    def take_seq(self) -> int:
        """The next sign-up number on this trip."""
        self.seq_counter += 1
        return self.seq_counter

    def next_meal_id(self) -> int:
        self.meal_counter += 1
        return self.meal_counter

    def next_cost_id(self) -> int:
        self.cost_counter += 1
        return self.cost_counter

    def meal(self, meal_id: int) -> Meal | None:
        for meal in self.meals:
            if meal.id == meal_id:
                return meal
        return None

    def to_dict(self, keep_reminder_marks: bool = True) -> dict:
        return {
            "id": self.id, "title": self.title, "starts_at": write_time(self.starts_at),
            "places": self.places, "created_by": self.created_by, "contacts": list(self.contacts),
            "cancelled": self.cancelled,
            "going": [booking.to_dict() for booking in self.going],
            "waiting": [booking.to_dict() for booking in self.waiting],
            "offer": self.offer.to_dict() if self.offer else None,
            "reminded": list(self.reminded) if keep_reminder_marks else [],
            "empty_place_alert_sent": self.empty_place_alert_sent,
            "reminder_round_done": self.reminder_round_done,
            "seq_counter": self.seq_counter,
            "rooms": [room.to_dict() for room in self.rooms],
            "beds": {str(member_id): room for member_id, room in self.beds.items()},
            "room_told": {str(member_id): room for member_id, room in self.room_told.items()},
            "pins": {str(member_id): room for member_id, room in self.pins.items()},
            "groups": [list(group) for group in self.groups],
            "bunk_requests": {str(member_id): list(emails) for member_id, emails in self.bunk_requests.items()},
            "needs_access": list(self.needs_access),
            "seats_seated": {str(member_id): seats for member_id, seats in self.seats_seated.items()},
            "meals": [meal.to_dict() for meal in self.meals],
            "meal_counter": self.meal_counter,
            "shopping": self.shopping.to_dict(),
            "costs": [cost.to_dict() for cost in self.costs],
            "cost_counter": self.cost_counter,
            "cost_log": list(self.cost_log),
            "late_leavers": [booking.to_dict() for booking in self.late_leavers],
            "settled": self.settled,
            "settled_at": write_time(self.settled_at) if self.settled_at else None,
        }

    @classmethod
    def from_dict(cls, data: dict) -> Trip:
        trip = cls(
            id=int(data["id"]), title=str(data["title"]), starts_at=read_time(data["starts_at"]),
            places=int(data["places"]), created_by=int(data.get("created_by", 0)),
            contacts=[int(member_id) for member_id in data.get("contacts", [])],
            cancelled=bool(data.get("cancelled", False)),
            going=[Booking.from_dict(item) for item in data.get("going", [])],
            waiting=[Booking.from_dict(item) for item in data.get("waiting", [])],
            offer=Offer.from_dict(data["offer"]) if data.get("offer") else None,
            reminded=[int(member_id) for member_id in data.get("reminded", [])],
            empty_place_alert_sent=bool(data.get("empty_place_alert_sent", False)),
            reminder_round_done=bool(data.get("reminder_round_done", False)),
            seq_counter=int(data.get("seq_counter", 0)),
            rooms=[Room.from_dict(item) for item in data.get("rooms", [])],
            beds={int(k): str(v) for k, v in data.get("beds", {}).items()},
            room_told={int(k): str(v) for k, v in data.get("room_told", {}).items()},
            pins={int(k): str(v) for k, v in data.get("pins", {}).items()},
            groups=[[int(member_id) for member_id in group] for group in data.get("groups", [])],
            bunk_requests={int(k): [str(e) for e in v] for k, v in data.get("bunk_requests", {}).items()},
            needs_access=[int(member_id) for member_id in data.get("needs_access", [])],
            seats_seated={int(k): int(v) for k, v in data.get("seats_seated", {}).items()},
            meals=[Meal.from_dict(item) for item in data.get("meals", [])],
            meal_counter=int(data.get("meal_counter", 0)),
            shopping=Shopping.from_dict(data.get("shopping", {})),
            costs=[Cost.from_dict(item) for item in data.get("costs", [])],
            cost_counter=int(data.get("cost_counter", 0)),
            cost_log=list(data.get("cost_log", [])),
            late_leavers=[Booking.from_dict(item) for item in data.get("late_leavers", [])],
            settled=bool(data.get("settled", False)),
            settled_at=read_time(data["settled_at"]) if data.get("settled_at") else None,
        )
        bookings = trip.going + trip.waiting
        if any(booking.seq == 0 for booking in bookings):
            # saved before sign-up order was kept: number the bookings in the order they stand
            for number, booking in enumerate(bookings, start=1):
                booking.seq = number
        trip.seq_counter = max([trip.seq_counter] + [booking.seq for booking in bookings])
        return trip


@dataclass
class ClubRecord:
    """Everything the club owns; this is what `GET /export` returns."""

    members: dict[int, Member] = field(default_factory=dict)
    trips: dict[int, Trip] = field(default_factory=dict)
    log: list[dict] = field(default_factory=list)
    mail_failures: list[dict] = field(default_factory=list)
    old_waiting_positions: dict[str, int] = field(default_factory=dict)  # where people stood before they left
    diets: dict[int, dict] = field(default_factory=dict)  # member id -> {"diet", "allergies", "notes"}

    def next_member_id(self) -> int:
        return max(self.members, default=0) + 1

    def next_trip_id(self) -> int:
        return max(self.trips, default=0) + 1

    def member(self, member_id: int) -> Member | None:
        return self.members.get(member_id)

    def to_dict(self, keep_reminder_marks: bool = True) -> dict:
        return {
            "members": [member.to_dict() for member in self.members.values()],
            "trips": [trip.to_dict(keep_reminder_marks) for trip in self.trips.values()],
            "log": list(self.log),
            "mail_failures": list(self.mail_failures),
            "old_waiting_positions": dict(self.old_waiting_positions),
            "diets": {str(member_id): dict(diet) for member_id, diet in self.diets.items()},
        }

    @classmethod
    def from_dict(cls, data: dict) -> ClubRecord:
        members = [Member.from_dict(item) for item in data.get("members", [])]
        trips = [Trip.from_dict(item) for item in data.get("trips", [])]
        return cls(
            members={member.id: member for member in members},
            trips={trip.id: trip for trip in trips},
            log=list(data.get("log", [])),
            mail_failures=list(data.get("mail_failures", [])),
            old_waiting_positions=dict(data.get("old_waiting_positions", {})),
            diets={int(k): dict(v) for k, v in data.get("diets", {}).items()},
        )
