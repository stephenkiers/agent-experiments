"""What the club keeps: members, trips, bookings, offers, the organiser log and failed mail.

A *booking* is one member, with no guest or one named guest. A *place* is one seat: a booking with
a guest takes two. A member holds at most one booking per trip. A trip keeps its
bookings in two ordered lists: `going` and `waiting` (first come, first served).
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

    @property
    def seats(self) -> int:
        if self.guest_name:
            return 2
        return 1

    def to_dict(self) -> dict:
        return {"member_id": self.member_id, "guest_name": self.guest_name}

    @classmethod
    def from_dict(cls, data: dict) -> Booking:
        return cls(int(data["member_id"]), data.get("guest_name") or None)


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
class Ingredient:
    item: str
    per_person: float
    unit: str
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
    """One meal on a trip. `ingredients` is the main dish; `variants` holds a whole other list for a diet.

    `skips` are the going members not eating it (their guests skip too). `flagged` are the allergens
    already mailed about and still present, so the same conflict is not mailed twice.
    """

    id: int
    name: str
    kind: str
    ingredients: list[Ingredient]
    variants: dict[str, list[Ingredient]] = field(default_factory=dict)
    cook: int | None = None
    shopper: int | None = None
    skips: list[int] = field(default_factory=list)
    flagged: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "kind": self.kind,
                "ingredients": [each.to_dict() for each in self.ingredients],
                "variants": {diet: [each.to_dict() for each in dish] for diet, dish in self.variants.items()},
                "cook": self.cook, "shopper": self.shopper,
                "skips": list(self.skips), "flagged": list(self.flagged)}

    @classmethod
    def from_dict(cls, data: dict) -> Meal:
        return cls(
            id=int(data["id"]), name=str(data["name"]), kind=str(data["kind"]),
            ingredients=[Ingredient.from_dict(each) for each in data.get("ingredients", [])],
            variants={diet: [Ingredient.from_dict(each) for each in dish]
                      for diet, dish in data.get("variants", {}).items()},
            cook=data.get("cook"), shopper=data.get("shopper"),
            skips=[int(member_id) for member_id in data.get("skips", [])],
            flagged=[str(word) for word in data.get("flagged", [])])


@dataclass
class BoughtLine:
    """One shopping line once the shopping is done. `bought` never shrinks; `told` is the
    quantity the shopper already knows about, so each increase is mailed once."""

    item: str
    unit: str
    bought: float = 0
    told: float = 0

    def to_dict(self) -> dict:
        return {"item": self.item, "unit": self.unit, "bought": self.bought, "told": self.told}

    @classmethod
    def from_dict(cls, data: dict) -> BoughtLine:
        return cls(str(data["item"]), str(data["unit"]), data.get("bought", 0), data.get("told", 0))


@dataclass
class Diet:
    """What a member eats. Private: see `meal_views` for who may see what."""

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
    meals: list[Meal] = field(default_factory=list)
    bought: list[BoughtLine] | None = None  # None until the shopping is marked done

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
            "meals": [meal.to_dict() for meal in self.meals],
            "bought": None if self.bought is None else [line.to_dict() for line in self.bought],
        }

    @classmethod
    def from_dict(cls, data: dict) -> Trip:
        return cls(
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
            meals=[Meal.from_dict(item) for item in data.get("meals", [])],
            bought=None if data.get("bought") is None else [BoughtLine.from_dict(item) for item in data["bought"]],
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
    last_meal_id: int = 0  # meal numbers are never reused

    def diet_of(self, member_id: int) -> Diet:
        return self.diets.get(member_id) or Diet()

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
            "diets": {str(member_id): diet.to_dict() for member_id, diet in self.diets.items()},
            "last_meal_id": self.last_meal_id,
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
            diets={int(member_id): Diet.from_dict(item) for member_id, item in data.get("diets", {}).items()},
            last_meal_id=int(data.get("last_meal_id", 0)),
        )
