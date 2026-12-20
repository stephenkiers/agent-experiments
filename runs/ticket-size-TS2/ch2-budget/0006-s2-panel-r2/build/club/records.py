"""What the club keeps: members, trips, bookings, offers, the organiser log and failed mail.

A *booking* is one member, with no guest or one named guest. A *place* is one seat: a booking with
a guest takes two. A member holds at most one booking per trip. A trip keeps its
bookings in two ordered lists: `going` and `waiting` (first come, first served).

A trip also keeps its accounts: what was spent (`costs`, with a history of every change), what is
needed to know who shares it, and the settlement once an organiser has settled.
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
class Cost:
    id: int
    description: str
    amount_pence: int
    paid_by: int
    entered_by: int

    def figures(self) -> dict:
        return {"description": self.description, "amount_pence": self.amount_pence, "paid_by": self.paid_by}

    def to_dict(self) -> dict:
        return {"id": self.id, **self.figures(), "entered_by": self.entered_by}

    @classmethod
    def from_dict(cls, data: dict) -> Cost:
        return cls(int(data["id"]), str(data["description"]), int(data["amount_pence"]),
                   int(data["paid_by"]), int(data["entered_by"]))


def _heads_from_dict(data: dict) -> dict[int, int]:
    """JSON turns member numbers used as keys into text; turn them back."""
    return {int(member_id): value for member_id, value in data.items()}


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
    signup_order: list[int] = field(default_factory=list)
    # member -> places they held when they dropped out inside the late window
    late_dropouts: dict[int, int] = field(default_factory=dict)
    # member -> places they held when the trip was cancelled
    held_when_cancelled: dict[int, int] | None = None
    costs: list[Cost] = field(default_factory=list)
    last_cost_id: int = 0
    cost_history: list[dict] = field(default_factory=list)
    settlement: dict | None = None      # the figures as settled; None while the accounts are open
    # member -> the [payee, pence] pairs the last settlement mail told them to pay
    told_to_pay: dict[int, list] = field(default_factory=dict)

    def note_signup(self, member_id: int) -> None:
        """A new sign-up goes to the end of the sign-up order."""
        if member_id in self.signup_order:
            self.signup_order.remove(member_id)
        self.signup_order.append(member_id)

    def cost(self, cost_id: int) -> Cost | None:
        return next((cost for cost in self.costs if cost.id == cost_id), None)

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
            "signup_order": list(self.signup_order),
            "late_dropouts": {str(key): value for key, value in self.late_dropouts.items()},
            "held_when_cancelled": None if self.held_when_cancelled is None else {
                str(key): value for key, value in self.held_when_cancelled.items()},
            "costs": [cost.to_dict() for cost in self.costs],
            "last_cost_id": self.last_cost_id,
            "cost_history": list(self.cost_history),
            "settlement": self.settlement,
            "told_to_pay": {str(key): value for key, value in self.told_to_pay.items()},
        }

    @classmethod
    def from_dict(cls, data: dict) -> Trip:
        held = data.get("held_when_cancelled")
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
            signup_order=[int(member_id) for member_id in data.get("signup_order", [])],
            late_dropouts=_heads_from_dict(data.get("late_dropouts", {})),
            held_when_cancelled=None if held is None else _heads_from_dict(held),
            costs=[Cost.from_dict(item) for item in data.get("costs", [])],
            last_cost_id=int(data.get("last_cost_id", 0)),
            cost_history=list(data.get("cost_history", [])),
            settlement=data.get("settlement"),
            told_to_pay=_heads_from_dict(data.get("told_to_pay", {})),
        )
        if "signup_order" not in data:  # saved before the order was kept: the best we know
            trip.signup_order = [booking.member_id for booking in trip.going + trip.waiting]
        return trip


@dataclass
class ClubRecord:
    """Everything the club owns; this is what `GET /export` returns."""

    members: dict[int, Member] = field(default_factory=dict)
    trips: dict[int, Trip] = field(default_factory=dict)
    log: list[dict] = field(default_factory=list)
    mail_failures: list[dict] = field(default_factory=list)
    old_waiting_positions: dict[str, int] = field(default_factory=dict)  # where people stood before they left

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
        )
