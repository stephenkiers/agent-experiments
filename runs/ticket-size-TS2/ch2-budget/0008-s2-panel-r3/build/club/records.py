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
    order: int = 0                 # place in the trip's sign-up order, from 1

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
class Leaver:
    """A booking given up in a way that may still have to be paid for: late, or after cancellation."""

    booking: Booking
    after_cancel: bool = False

    def to_dict(self) -> dict:
        return {**self.booking.to_dict(), "after_cancel": self.after_cancel}

    @classmethod
    def from_dict(cls, data: dict) -> Leaver:
        return cls(Booking.from_dict(data), bool(data.get("after_cancel", False)))


@dataclass
class Cost:
    id: int
    description: str
    amount_pence: int
    paid_by: int

    def figures(self) -> dict:
        return {"description": self.description, "amount_pence": self.amount_pence, "paid_by": self.paid_by}

    def to_dict(self) -> dict:
        return {"id": self.id, **self.figures()}

    @classmethod
    def from_dict(cls, data: dict) -> Cost:
        return cls(int(data["id"]), str(data["description"]), int(data["amount_pence"]), int(data["paid_by"]))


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
    leavers: list[Leaver] = field(default_factory=list)
    costs: list[Cost] = field(default_factory=list)
    next_cost_id: int = 1
    cost_history: list[dict] = field(default_factory=list)
    settlement: dict | None = None   # the frozen figures while the trip is settled
    money_told: bool = False         # the people who owe are mailed only once

    def next_order(self) -> int:
        bookings = self.going + self.waiting + [leaver.booking for leaver in self.leavers]
        return max((booking.order for booking in bookings), default=0) + 1

    def forget_leaver(self, member_id: int) -> None:
        self.leavers = [leaver for leaver in self.leavers if leaver.booking.member_id != member_id]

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
            "leavers": [leaver.to_dict() for leaver in self.leavers],
            "costs": [cost.to_dict() for cost in self.costs],
            "next_cost_id": self.next_cost_id,
            "cost_history": list(self.cost_history),
            "settlement": self.settlement,
            "money_told": self.money_told,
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
            leavers=[Leaver.from_dict(item) for item in data.get("leavers", [])],
            costs=[Cost.from_dict(item) for item in data.get("costs", [])],
            next_cost_id=int(data.get("next_cost_id", 1)),
            cost_history=list(data.get("cost_history", [])),
            settlement=data.get("settlement"),
            money_told=bool(data.get("money_told", False)),
        )
        # Records saved before sign-up order was kept: the lists' own order is the best there is.
        for booking in trip.going + trip.waiting:
            if not booking.order:
                booking.order = trip.next_order()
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
