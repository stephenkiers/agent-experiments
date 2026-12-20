"""What the club keeps: members, trips, bookings, offers, the organiser log and failed mail.

A *booking* is one member, with no guest or one named guest. A *place* is one seat: a booking with
a guest takes two. A member holds at most one booking per trip. A trip keeps its
bookings in two ordered lists: `going` and `waiting` (first come, first served).
"""

from __future__ import annotations

# A refusal: something the club will not do, told in a plain sentence.


class Refusal(Exception):
    """Raised by the club's rules; the web layer turns it into a 4xx reply.

    `message` is what a member reads. `code` is a short name for the refusal.
    """

    def __init__(self, status: int, message: str, code: str):
        super().__init__(message)
        self.status = status
        self.message = message
        self.code = code


def not_found(what: str = "trip") -> Refusal:
    return Refusal(404, f"We could not find that {what}.", f"{what}_not_found")


def organisers_only() -> Refusal:
    return Refusal(403, "Only an organiser can do that.", "organiser_only")


def please_log_in() -> Refusal:
    return Refusal(401, "Please log in again to carry on.", "not_logged_in")


def bad_request(message: str, code: str = "bad_request") -> Refusal:
    return Refusal(400, message, code)

# Money: whole pence as integers everywhere inside the club, pounds and pence only at the edge.
#
# A member types an amount as people do: an optional currency sign, a point or a comma before the
# pence, at most two figures of pence. Anything finer is refused, never rounded.


import re


_TYPED = re.compile(r"(?:[£€$]\s*)?(\d+)(?:[.,](\d{1,2}))?")


class BadAmount(ValueError):
    """The text is not an amount; the message says what is wanted, in plain words."""


def parse_pounds(value: object) -> int:
    """Pence for what a member typed: '12.50', '£12.50', '12,5', '12' or a plain number."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise BadAmount("Please give the amount as pounds and pence, such as 12.50.")
    text = str(value).strip()
    found = _TYPED.fullmatch(text)
    if not found:
        raise BadAmount("The amount must be pounds and pence such as 12.50, with at most two figures "
                        "after the point.")
    pounds, pence = found.group(1), (found.group(2) or "").ljust(2, "0")
    return int(pounds) * 100 + int(pence or 0)


def amount_as_float(pence: int, symbol: str) -> str:
    """12.50 with the club's currency sign in front, for people to read."""
    sign = "-" if pence < 0 else ""
    return f"{sign}{symbol}{abs(pence) // 100}.{abs(pence) % 100:02d}"

# Time: the club's clock (which the tests move through `now.txt`) and how times are written.


import threading
from datetime import datetime, timezone, tzinfo
from pathlib import Path


def read_time(text: str) -> datetime:
    """Read an ISO 8601 time. A time with no zone is taken as UTC. Raises ValueError."""
    text = text.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def write_time(moment: datetime) -> str:
    """The way every time leaves the server: UTC, to the second, with a `Z`."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def club_time_text(moment: datetime, zone: tzinfo) -> str:
    """A time as a member reads it in a mail: 'Saturday 1 May 2027 at 09:00' in the club's zone."""
    local = moment.astimezone(zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


class Clock:
    """Real time, unless `DATA_DIR/now.txt` holds a time, which is read afresh on every call."""

    def __init__(self, data_dir: Path):
        self._now_file = data_dir / "now.txt"
        self._last_good: datetime | None = None
        self._guard = threading.Lock()

    def now(self) -> datetime:
        try:
            text = self._now_file.read_text()
        except OSError:
            return datetime.now(timezone.utc)
        try:
            moment = read_time(text)
        except ValueError:
            # The file is being rewritten; keep the last time we could read.
            with self._guard:
                return self._last_good or datetime.now(timezone.utc)
        with self._guard:
            self._last_good = moment
        return moment

# What the club keeps about rooms on a trip (saved and exported with the trip).


from dataclasses import dataclass, field

@dataclass
class Room:
    name: str
    beds: int
    accessible: bool = False

    def to_dict(self) -> dict:
        return {"name": self.name, "beds": self.beds, "accessible": self.accessible}

    @classmethod
    def from_dict(cls, data: dict) -> Room:
        return cls(str(data["name"]), int(data["beds"]), bool(data.get("accessible", False)))


@dataclass
class Hut:
    rooms: list[Room] = field(default_factory=list)
    assigned: dict[int, str] = field(default_factory=dict)      # member id -> room name
    told: dict[int, str] = field(default_factory=dict)          # member id -> room they were last told
    requests: dict[int, list[str]] = field(default_factory=dict)  # member id -> addresses asked for
    needs: list[int] = field(default_factory=list)              # members who need an accessible room
    pins: dict[int, str] = field(default_factory=dict)          # organiser placements
    groups: list[list[int]] = field(default_factory=list)       # people who stay together
    seats: dict[int, int] = field(default_factory=dict, repr=False)  # beds a booking needs (member, plus guest); not saved

    def room(self, name: str) -> Room | None:
        return next((room for room in self.rooms if room.name == name), None)

    def occupants(self, name: str, order: dict[int, int]) -> list[int]:
        return sorted((m for m, room in self.assigned.items() if room == name), key=order.get)

    def to_dict(self) -> dict:
        return {
            "rooms": [room.to_dict() for room in self.rooms],
            "assigned": {str(m): room for m, room in self.assigned.items()},
            "told": {str(m): room for m, room in self.told.items()},
            "requests": {str(m): list(emails) for m, emails in self.requests.items()},
            "needs": list(self.needs),
            "pins": {str(m): room for m, room in self.pins.items()},
            "groups": [list(group) for group in self.groups],
        }

    @classmethod
    def from_dict(cls, data: dict) -> Hut:
        return cls(
            rooms=[Room.from_dict(item) for item in data.get("rooms", [])],
            assigned={int(m): str(room) for m, room in data.get("assigned", {}).items()},
            told={int(m): str(room) for m, room in data.get("told", {}).items()},
            requests={int(m): [str(e) for e in emails] for m, emails in data.get("requests", {}).items()},
            needs=[int(m) for m in data.get("needs", [])],
            pins={int(m): str(room) for m, room in data.get("pins", {}).items()},
            groups=[[int(m) for m in group] for group in data.get("groups", [])],
        )

# What the club keeps about a trip's money: the costs, the record of changes to them, who dropped
# out late, and whether the accounts are settled. Plain data; the rules are in budget.py.


from dataclasses import dataclass, field


@dataclass
class Cost:
    id: int
    description: str
    amount_pence: int
    paid_by: int
    entered_by: int
    at: str

    def to_dict(self) -> dict:
        return {"id": self.id, "description": self.description, "amount_pence": self.amount_pence,
                "paid_by": self.paid_by, "entered_by": self.entered_by, "at": self.at}

    @classmethod
    def from_dict(cls, data: dict) -> Cost:
        return cls(int(data["id"]), str(data["description"]), int(data["amount_pence"]),
                   int(data["paid_by"]), int(data["entered_by"]), str(data["at"]))


@dataclass
class Ledger:
    """One trip's accounts. `settled` holds the frozen figures once an organiser has settled."""

    costs: list[Cost] = field(default_factory=list)
    log: list[dict] = field(default_factory=list)
    late_drops: list[dict] = field(default_factory=list)   # {"member_id", "heads"}, oldest first
    next_cost_id: int = 1
    settled: dict | None = None

    def replay_log(self) -> list[Cost]:
        """The costs as the change record says they should be, for checking a ledger after an import."""
        rebuilt: dict[int, Cost] = {}
        for entry in self.log:
            after = entry.get("after")
            cost_id = entry.get("cost_id")
            if entry.get("action") == "deleted" or after is None:
                rebuilt.pop(cost_id, None)
                continue
            known = rebuilt.get(cost_id) or self.cost(cost_id)
            rebuilt[cost_id] = Cost(cost_id, after["description"], after["amount_pence"], after["paid_by"],
                                    known.entered_by if known else after["paid_by"],
                                    known.at if known else entry.get("at", ""))
        return [rebuilt[cost_id] for cost_id in sorted(rebuilt)]

    def cost(self, cost_id: int) -> Cost | None:
        return next((cost for cost in self.costs if cost.id == cost_id), None)

    def to_dict(self) -> dict:
        return {"costs": [cost.to_dict() for cost in self.costs], "log": list(self.log),
                "late_drops": [dict(drop) for drop in self.late_drops],
                "next_cost_id": self.next_cost_id, "settled": self.settled}

    @classmethod
    def from_dict(cls, data: dict) -> Ledger:
        return cls([Cost.from_dict(item) for item in data.get("costs", [])], list(data.get("log", [])),
                   [dict(item) for item in data.get("late_drops", [])],
                   int(data.get("next_cost_id", 1)), data.get("settled"))

# What the club keeps for meals: each trip's plan, and each member's own dietary needs.
#
# Both live in the club's record (`ClubRecord.meal_plans` and `.diets`), so the export and the
# import carry them.


from dataclasses import dataclass, field


@dataclass
class Ingredient:
    item: str
    per_person: float
    unit: str
    allergens: list[str] = field(default_factory=list)

    @property
    def key(self) -> str:
        """Lines of the same item and unit are one line on the shopping list."""
        return f"{self.item.strip().lower()}|{self.unit}"

    def to_dict(self) -> dict:
        return {"item": self.item, "per_person": self.per_person, "unit": self.unit,
                "allergens": list(self.allergens)}

    @classmethod
    def from_dict(cls, data: dict) -> Ingredient:
        return cls(str(data["item"]), data["per_person"], str(data["unit"]),
                   [str(a) for a in data.get("allergens", [])])


@dataclass
class Meal:
    id: int
    name: str
    kind: str
    ingredients: list[Ingredient]
    variants: dict[str, list[Ingredient]] = field(default_factory=dict)
    cook: int | None = None
    shopper: int | None = None
    skipped: list[int] = field(default_factory=list)   # members who are not eating this meal

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "kind": self.kind,
                "ingredients": [i.to_dict() for i in self.ingredients],
                "variants": {diet: [i.to_dict() for i in items] for diet, items in self.variants.items()},
                "cook": self.cook, "shopper": self.shopper, "skipped": list(self.skipped)}

    @classmethod
    def from_dict(cls, data: dict) -> Meal:
        return cls(int(data["id"]), str(data["name"]), str(data["kind"]),
                   [Ingredient.from_dict(i) for i in data.get("ingredients", [])],
                   {diet: [Ingredient.from_dict(i) for i in items]
                    for diet, items in data.get("variants", {}).items()},
                   data.get("cook"), data.get("shopper"), [int(m) for m in data.get("skipped", [])])


@dataclass
class Shopped:
    """The shopping that was done: what was bought, and what has already been flagged as short."""

    at: str
    by: int
    bought: dict[str, float]
    flagged: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"at": self.at, "by": self.by, "bought": dict(self.bought), "flagged": dict(self.flagged)}

    @classmethod
    def from_dict(cls, data: dict) -> Shopped:
        return cls(str(data["at"]), int(data["by"]), dict(data.get("bought", {})), dict(data.get("flagged", {})))


@dataclass
class TripMeals:
    meals: list[Meal] = field(default_factory=list)
    next_id: int = 1
    shopped: Shopped | None = None
    allergies_flagged: list[str] = field(default_factory=list)   # "meal id:allergen", told once

    def meal(self, meal_id: int) -> Meal | None:
        return next((meal for meal in self.meals if meal.id == meal_id), None)

    def to_dict(self) -> dict:
        return {"meals": [m.to_dict() for m in self.meals], "next_id": self.next_id,
                "shopped": self.shopped.to_dict() if self.shopped else None,
                "allergies_flagged": list(self.allergies_flagged)}

    @classmethod
    def from_dict(cls, data: dict) -> TripMeals:
        return cls([Meal.from_dict(m) for m in data.get("meals", [])], int(data.get("next_id", 1)),
                   Shopped.from_dict(data["shopped"]) if data.get("shopped") else None,
                   list(data.get("allergies_flagged", [])))


@dataclass
class Diet:
    """A member's own dietary needs. Private to them and the organisers."""

    diet: str = "none"
    allergies: list[str] = field(default_factory=list)
    notes: str = ""

    def to_dict(self) -> dict:
        return {"diet": self.diet, "allergies": list(self.allergies), "notes": self.notes}

    @classmethod
    def from_dict(cls, data: dict) -> Diet:
        return cls(str(data.get("diet", "none")), [str(a) for a in data.get("allergies", [])],
                   str(data.get("notes", "")))


from dataclasses import dataclass, field
from datetime import datetime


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
        # a guest does not take a place of their own; they share the member's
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
    hut: Hut | None = None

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
            "hut": self.hut.to_dict() if self.hut else None,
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
            hut=Hut.from_dict(data["hut"]) if data.get("hut") else None,
        )


@dataclass
class ClubRecord:
    """Everything the club owns; this is what `GET /export` returns."""

    members: dict[int, Member] = field(default_factory=dict)
    trips: dict[int, Trip] = field(default_factory=dict)
    log: list[dict] = field(default_factory=list)
    mail_failures: list[dict] = field(default_factory=list)
    old_waiting_positions: dict[str, int] = field(default_factory=dict)  # where people stood before they left
    meal_plans: dict[int, TripMeals] = field(default_factory=dict)   # trip id -> its meals
    diets: dict[int, Diet] = field(default_factory=dict)             # member id -> dietary needs
    ledgers: dict[int, Ledger] = field(default_factory=dict)  # B: shared costs, by trip

    def merge_import(self, other: ClubRecord) -> list[str]:
        """Bring in an older export on top of what is here: members by address, trips by id.
        Returns what could not be brought in, in plain words."""
        problems = []
        by_address = {m.email.strip().lower(): m for m in self.members.values()}
        renumbered: dict[int, int] = {}
        for member in other.members.values():
            mine = by_address.get(member.email.strip().lower())
            if mine is not None:
                renumbered[member.id] = mine.id
                continue
            new_id = self.next_member_id()
            renumbered[member.id] = new_id
            self.members[new_id] = Member(new_id, member.email, member.name, member.phone, member.organiser,
                                          member.active)
        for trip in other.trips.values():
            if trip.id in self.trips:
                problems.append(f"Trip {trip.id} ({trip.title}) is already here and was left alone.")
                continue
            for booking in trip.going + trip.waiting:
                booking.member_id = renumbered.get(booking.member_id, booking.member_id)
            trip.contacts = [renumbered.get(m, m) for m in trip.contacts]
            self.trips[trip.id] = trip
        self.log.extend(other.log)
        return problems

    def to_csv_rows(self) -> list[list[str]]:
        rows = [["trip", "starts_at", "member", "email", "status", "guest"]]
        for trip in self.trips.values():
            for status, bookings in (("going", trip.going), ("waiting", trip.waiting)):
                for booking in bookings:
                    member = self.member(booking.member_id)
                    rows.append([trip.title, write_time(trip.starts_at), member.name if member else "",
                                 member.email if member else "", status, booking.guest_name or ""])
        return rows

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
            "meal_plans": {str(trip_id): plan.to_dict() for trip_id, plan in self.meal_plans.items()},
            "diets": {str(member_id): diet.to_dict() for member_id, diet in self.diets.items()},
            "ledgers": {str(trip_id): ledger.to_dict() for trip_id, ledger in self.ledgers.items()},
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
            meal_plans={int(k): TripMeals.from_dict(v) for k, v in data.get("meal_plans", {}).items()},
            diets={int(k): Diet.from_dict(v) for k, v in data.get("diets", {}).items()},
            ledgers={int(trip_id): Ledger.from_dict(item) for trip_id, item in data.get("ledgers", {}).items()},
        )
