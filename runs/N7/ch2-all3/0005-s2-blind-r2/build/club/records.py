"""What the club keeps: members, trips, bookings, offers, the organiser log, failed mail, and for each
trip its room plan, meals, shopping and costs. Diets are kept per member.

A *booking* is one member, with no guest or one named guest. A *place* is one seat: a booking with
a guest takes two. A member holds at most one booking per trip. A trip keeps its bookings in two
ordered lists: `going` and `waiting` (first come, first served). A booking that gets a place is
numbered in `order`: the sign-up order that costs are shared in.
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
    order: int = 0

    @property
    def seats(self) -> int:
        if self.guest_name:
            return 2
        return 1

    def to_dict(self) -> dict:
        return {"member_id": self.member_id, "guest_name": self.guest_name, "order": self.order}

    @classmethod
    def from_dict(cls, data: dict) -> Booking:
        return cls(int(data["member_id"]), data.get("guest_name") or None, int(data.get("order", 0)))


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
    """A named space with beds on a hut trip. `accessible` means no stairs."""

    name: str
    beds: int
    accessible: bool = False

    def to_dict(self) -> dict:
        return {"name": self.name, "beds": self.beds, "accessible": self.accessible}

    @classmethod
    def from_dict(cls, data: dict) -> Room:
        return cls(str(data["name"]), int(data["beds"]), bool(data.get("accessible", False)))


@dataclass
class LateLeaver:
    """Someone who dropped out inside the late window. They keep their share of the costs, not their
    bed or their meals. `order` is their place in the sign-up order; `guest` says a guest went too."""

    order: int
    guest: bool

    def to_dict(self) -> dict:
        return {"order": self.order, "guest": self.guest}

    @classmethod
    def from_dict(cls, data: dict) -> LateLeaver:
        return cls(int(data["order"]), bool(data.get("guest", False)))


@dataclass
class Ingredient:
    item: str
    per_person: float
    unit: str                                   # g, ml or each
    allergens: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"item": self.item, "per_person": self.per_person, "unit": self.unit,
                "allergens": list(self.allergens)}

    @classmethod
    def from_dict(cls, data: dict) -> Ingredient:
        return cls(str(data["item"]), data["per_person"], str(data["unit"]),
                   [str(word) for word in data.get("allergens", [])])


@dataclass
class Meal:
    """A dish or a meal on a trip. `variants` holds the ingredients for a diet (for example
    "vegan"); `skips` are the members who have stepped out of it; `flagged` are the allergens
    already announced to the cook, so each conflict is announced once."""

    id: int
    name: str
    kind: str
    ingredients: list[Ingredient] = field(default_factory=list)
    variants: dict[str, list[Ingredient]] = field(default_factory=dict)
    cook: int | None = None
    shopper: int | None = None
    skips: list[int] = field(default_factory=list)
    flagged: list[str] = field(default_factory=list)
    cook_told: int | None = None  # the cook last mailed the conflicts on this meal

    def to_dict(self) -> dict:
        return {
            "id": self.id, "name": self.name, "kind": self.kind,
            "ingredients": [item.to_dict() for item in self.ingredients],
            "variants": {diet: [item.to_dict() for item in items] for diet, items in self.variants.items()},
            "cook": self.cook, "shopper": self.shopper, "skips": list(self.skips),
            "flagged": list(self.flagged), "cook_told": self.cook_told,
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
            flagged=[str(word) for word in data.get("flagged", [])],
            cook_told=data.get("cook_told"),
        )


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
class Diet:
    """A member's own diet, allergies and private notes."""

    diet: str = "none"
    allergies: list[str] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> dict:
        return {"diet": self.diet, "allergies": list(self.allergies), "notes": self.notes}

    @classmethod
    def from_dict(cls, data: dict) -> Diet:
        return cls(str(data.get("diet", "none")), [str(word) for word in data.get("allergies", [])],
                   str(data.get("notes", "")))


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
    rooms: list[Room] = field(default_factory=list)
    seating: dict[int, str] = field(default_factory=dict)        # member id -> room name, if they have a bed
    pins: dict[int, str] = field(default_factory=dict)           # placed by hand by an organiser
    groups: list[list[int]] = field(default_factory=list)        # people never to be split
    bunk_requests: dict[int, list[str]] = field(default_factory=dict)  # member id -> addresses named
    accessible_needs: list[int] = field(default_factory=list)
    told_rooms: dict[int, str] = field(default_factory=dict)     # the room each person was last mailed
    guest_growth: list[int] = field(default_factory=list)        # booked a guest, and still without a bed
    late_leavers: dict[int, LateLeaver] = field(default_factory=dict)
    next_order: int = 1
    # meals and shopping
    meals: list[Meal] = field(default_factory=list)
    next_meal_id: int = 1
    shopped: bool = False
    bought: dict[str, float] = field(default_factory=dict)            # "item|unit" -> quantity bought
    seen_quantities: dict[str, float] = field(default_factory=dict)   # quantities last accounted for
    # costs
    costs: list[Cost] = field(default_factory=list)
    next_cost_id: int = 1
    cost_history: list[dict] = field(default_factory=list)
    settled: bool = False
    settled_at: datetime | None = None

    def has_started(self, now: datetime) -> bool:
        return now >= self.starts_at

    def is_open(self, now: datetime) -> bool:
        """Open for sign-ups and changes to who is going: not cancelled, not started."""
        return not self.cancelled and not self.has_started(now)

    def seat_booking(self, booking: Booking) -> None:
        """A booking gets a place: it joins `going` and is numbered in the sign-up order."""
        booking.order = self.next_order
        self.next_order += 1
        self.going.append(booking)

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

    def meal(self, meal_id: int) -> Meal | None:
        for meal in self.meals:
            if meal.id == meal_id:
                return meal
        return None

    def cost(self, cost_id: int) -> Cost | None:
        for cost in self.costs:
            if cost.id == cost_id:
                return cost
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
            "rooms": [room.to_dict() for room in self.rooms],
            "seating": {str(member_id): room for member_id, room in self.seating.items()},
            "pins": {str(member_id): room for member_id, room in self.pins.items()},
            "groups": [list(group) for group in self.groups],
            "bunk_requests": {str(member_id): list(addresses)
                              for member_id, addresses in self.bunk_requests.items()},
            "accessible_needs": list(self.accessible_needs),
            "told_rooms": {str(member_id): room for member_id, room in self.told_rooms.items()},
            "guest_growth": list(self.guest_growth),
            "late_leavers": {str(member_id): leaver.to_dict()
                             for member_id, leaver in self.late_leavers.items()},
            "next_order": self.next_order,
            "meals": [meal.to_dict() for meal in self.meals],
            "next_meal_id": self.next_meal_id,
            "shopped": self.shopped,
            "bought": dict(self.bought),
            "seen_quantities": dict(self.seen_quantities),
            "costs": [cost.to_dict() for cost in self.costs],
            "next_cost_id": self.next_cost_id,
            "cost_history": list(self.cost_history),
            "settled": self.settled,
            "settled_at": write_time(self.settled_at) if self.settled_at else None,
        }

    @classmethod
    def from_dict(cls, data: dict) -> Trip:
        going = [Booking.from_dict(item) for item in data.get("going", [])]
        waiting = [Booking.from_dict(item) for item in data.get("waiting", [])]
        next_order = int(data.get("next_order", 1))
        for booking in going:  # saved before sign-up order was kept: number them as they stand
            if booking.order == 0:
                booking.order = next_order
                next_order += 1
        next_order = max([next_order] + [booking.order + 1 for booking in going])
        settled_at = data.get("settled_at")
        return cls(
            id=int(data["id"]), title=str(data["title"]), starts_at=read_time(data["starts_at"]),
            places=int(data["places"]), created_by=int(data.get("created_by", 0)),
            contacts=[int(member_id) for member_id in data.get("contacts", [])],
            cancelled=bool(data.get("cancelled", False)),
            going=going,
            waiting=waiting,
            offer=Offer.from_dict(data["offer"]) if data.get("offer") else None,
            reminded=[int(member_id) for member_id in data.get("reminded", [])],
            empty_place_alert_sent=bool(data.get("empty_place_alert_sent", False)),
            reminder_round_done=bool(data.get("reminder_round_done", False)),
            rooms=[Room.from_dict(item) for item in data.get("rooms", [])],
            seating={int(k): str(v) for k, v in data.get("seating", {}).items()},
            pins={int(k): str(v) for k, v in data.get("pins", {}).items()},
            groups=[[int(member_id) for member_id in group] for group in data.get("groups", [])],
            bunk_requests={int(k): [str(a) for a in v] for k, v in data.get("bunk_requests", {}).items()},
            accessible_needs=[int(member_id) for member_id in data.get("accessible_needs", [])],
            told_rooms={int(k): str(v) for k, v in data.get("told_rooms", {}).items()},
            guest_growth=[int(member_id) for member_id in data.get("guest_growth", [])],
            late_leavers={int(k): LateLeaver.from_dict(v) for k, v in data.get("late_leavers", {}).items()},
            next_order=next_order,
            meals=[Meal.from_dict(item) for item in data.get("meals", [])],
            next_meal_id=int(data.get("next_meal_id", 1)),
            shopped=bool(data.get("shopped", False)),
            bought={str(k): float(v) for k, v in data.get("bought", {}).items()},
            seen_quantities={str(k): float(v) for k, v in data.get("seen_quantities", {}).items()},
            costs=[Cost.from_dict(item) for item in data.get("costs", [])],
            next_cost_id=int(data.get("next_cost_id", 1)),
            cost_history=list(data.get("cost_history", [])),
            settled=bool(data.get("settled", False)),
            settled_at=read_time(settled_at) if settled_at else None,
        )


@dataclass
class ClubRecord:
    """Everything the club owns; this is what `GET /export` returns."""

    members: dict[int, Member] = field(default_factory=dict)
    trips: dict[int, Trip] = field(default_factory=dict)
    log: list[dict] = field(default_factory=list)
    mail_failures: list[dict] = field(default_factory=list)
    old_waiting_positions: dict[str, int] = field(default_factory=dict)  # where people stood before they left
    diets: dict[int, Diet] = field(default_factory=dict)

    def next_member_id(self) -> int:
        return max(self.members, default=0) + 1

    def next_trip_id(self) -> int:
        return max(self.trips, default=0) + 1

    def member(self, member_id: int) -> Member | None:
        return self.members.get(member_id)

    def diet_of(self, member_id: int) -> Diet:
        return self.diets.get(member_id, Diet())

    def to_dict(self, keep_reminder_marks: bool = True) -> dict:
        return {
            "members": [member.to_dict() for member in self.members.values()],
            "trips": [trip.to_dict(keep_reminder_marks) for trip in self.trips.values()],
            "log": list(self.log),
            "mail_failures": list(self.mail_failures),
            "old_waiting_positions": dict(self.old_waiting_positions),
            "diets": {str(member_id): diet.to_dict() for member_id, diet in self.diets.items()},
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
            diets={int(k): Diet.from_dict(v) for k, v in data.get("diets", {}).items()},
        )
