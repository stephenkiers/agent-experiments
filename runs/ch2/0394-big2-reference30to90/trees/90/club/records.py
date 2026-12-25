"""What the club keeps: members, trips, bookings, offers, the organiser log and failed mail.

A *booking* is one member, with no guest or one named guest. A *place* is one seat: a booking with
a guest takes two. A member holds at most one booking per trip. A trip keeps its
bookings in two ordered lists: `going` and `waiting` (first come, first served).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, tzinfo
from zoneinfo import ZoneInfo

from .away_days import read_saved
from .cabin_records import Hut
from .clock import is_time_zone, read_time, write_time
from .meal_records import Diet, TripMeals
from .ledger import Ledger
from .polls import Poll

# The two kinds of offer for a free place nobody was given automatically.
HELD_FOR_ONE = "held"         # held for one waiting pair for a set time
FIRST_TO_ACCEPT = "open"      # last hours before the trip, everyone waiting is asked
TOLD_FIRST = "told"           # the first waiting was told


FORMER_MEMBER = "Former member"  # what shows wherever the name of someone who was forgotten would


def _read_emergency(value: object) -> dict | None:
    """An emergency contact as saved or exported; an older record has none."""
    if not isinstance(value, dict):
        return None
    return {"name": str(value.get("name", "")), "phone": str(value.get("phone", ""))}


def _read_trip_zone(zone: object) -> str | None:
    """A trip's time zone as saved or exported; an older record has none."""
    if zone is None:
        return None
    if not (isinstance(zone, str) and is_time_zone(zone)):
        raise ValueError(f"unknown time zone {zone!r}")
    return zone


def _read_deleted(item: dict) -> dict:
    """A deleted trip as saved or exported; an older export has none."""
    return {"id": int(item["id"]), "title": str(item["title"]), "starts_at": str(item["starts_at"]),
            "deleted_at": str(item["deleted_at"]), "deleted_by": str(item["deleted_by"])}


@dataclass
class Member:
    id: int
    email: str
    name: str
    phone: str
    organiser: bool
    active: bool = True
    timezone: str | None = None
    former_emails: list[str] = field(default_factory=list)  # addresses this member has moved away from
    known_as: str | None = None  # the name people use; takes the place of the first word of `name`
    emergency: dict | None = None  # {"name", "phone"}: who to ring; only organisers ever read it
    forgotten: bool = False  # asked to be forgotten: all that was theirs is gone, and the name reads `Former member`
    second_email: str | None = None  # a second address that gets every mail too (but not login links it was not asked for)
    away: list[dict] = field(default_factory=list)  # times away: {"from", "to"} days, both included
    own_copies: bool = True  # mailed about what they do themselves (Change 87)

    @property
    def shown_name(self) -> str:
        """The name the club shows: `known_as` in place of the first word of `name`."""
        if self.forgotten:
            return FORMER_MEMBER
        if not self.known_as:
            return self.name
        rest = self.name.split(None, 1)
        return f"{self.known_as} {rest[1]}" if len(rest) > 1 else self.known_as

    @property
    def short_name(self) -> str:
        """'Mary O.' for 'Mary O'Brien'; a one-word name is shown whole."""
        if self.forgotten:
            return FORMER_MEMBER
        words = self.shown_name.split()
        if len(words) < 2:
            return self.shown_name.strip()
        return f"{words[0]} {words[-1][0]}."

    def name_seen_by(self, reader: Member | None) -> str:
        """The full name for organisers and for the member themself; the short one for anyone else."""
        if reader is not None and (reader.organiser or reader.id == self.id):
            return self.shown_name
        return self.short_name

    def to_dict(self) -> dict:
        data = {"id": self.id, "email": self.email, "name": self.name, "phone": self.phone,
                "organiser": self.organiser, "active": self.active,
                "timezone": self.timezone}
        data["known_as"] = self.known_as
        data["emergency"] = dict(self.emergency) if self.emergency else None
        if self.former_emails:
            data["former_emails"] = list(self.former_emails)
        if self.forgotten:
            data["forgotten"] = True
        data["second_email"] = self.second_email
        data["away"] = [dict(each) for each in self.away]
        data["own_copies"] = self.own_copies
        return data

    @classmethod
    def from_dict(cls, data: dict) -> Member:
        zone = data.get("timezone")
        if zone is not None and not (isinstance(zone, str) and is_time_zone(zone)):
            raise ValueError(f"unknown time zone {zone!r}")
        return cls(int(data["id"]), str(data["email"]), str(data["name"]), str(data.get("phone", "")),
                   bool(data["organiser"]), bool(data.get("active", True)), zone,
                   [str(email) for email in data.get("former_emails", [])],
                   known_as=data.get("known_as") or None, emergency=_read_emergency(data.get("emergency")),
                   forgotten=bool(data.get("forgotten", False)),
                   second_email=(str(data["second_email"]).strip() or None) if data.get("second_email") else None,
                   away=read_saved(data.get("away")),
                   own_copies=data.get("own_copies", True) is not False)


@dataclass
class Guest:
    name: str
    diet: str = "none"
    allergies: list[str] = field(default_factory=list)
    present: bool | None = None  # the register: True there, False absent, None not marked


def same_name(a: str, b: str) -> bool:
    """Two guest names are the same when they differ only in capitals (and spaces at either end)."""
    return a.strip().casefold() == b.strip().casefold()


@dataclass
class Booking:
    member_id: int
    guests: list[Guest] = field(default_factory=list)  # in the order they were added
    bed: bool = True  # False: this booking, guests included, needs no bed in the trip's rooms
    answers: dict[int, str] = field(default_factory=dict)  # question id -> the answer given
    present: bool | None = None        # the register: True there, False absent, None not marked
    since: datetime | None = None      # when they joined the waiting list; None if not known or never waited

    @property
    def guest_name(self) -> str | None:
        """All the guests' names with ` + ` between; None without guests."""
        return " + ".join(g.name for g in self.guests) if self.guests else None

    @property
    def guest_diet(self) -> str:
        return self.guests[0].diet if self.guests else "none"

    @property
    def guest_allergies(self) -> list[str]:
        return list(self.guests[0].allergies) if self.guests else []

    @property
    def guest_present(self) -> bool | None:
        """True when at least one guest is there; None when no guest is marked or there is none."""
        marks = [g.present for g in self.guests if g.present is not None]
        if not marks:
            return None
        return any(marks)

    def guest_named(self, name: str) -> Guest | None:
        return next((g for g in self.guests if same_name(g.name, name)), None)

    def leave_guest_behind(self, keep: int = 0) -> None:
        """Only the first `keep` guests stay on the booking."""
        del self.guests[keep:]

    def take_guest(self, name: str, diet: str | None = None, allergies: list[str] | None = None) -> Guest:
        """A guest comes onto the booking; they are there when their member is, if that is marked."""
        guest = Guest(name, diet if diet is not None else "none", list(allergies or []), self.present)
        self.guests.append(guest)
        return guest

    @property
    def seats(self) -> int:
        return 1 + len(self.guests)

    def to_dict(self) -> dict:
        """The first guest is written as a booking has always had one; any more follow in `more_guests`."""
        first = self.guests[0] if self.guests else None
        data = {"member_id": self.member_id, "guest_name": first.name if first else None, "bed": self.bed}
        if first:
            data.update(guest_diet=first.diet, guest_allergies=list(first.allergies))
            if first.present is not None:
                data["guest_present"] = first.present
            if len(self.guests) > 1:
                data["more_guests"] = [{"name": g.name, "diet": g.diet, "allergies": list(g.allergies),
                                        **({"present": g.present} if g.present is not None else {})}
                                       for g in self.guests[1:]]
        if self.answers:
            data["answers"] = {str(question_id): answer for question_id, answer in self.answers.items()}
        if self.present is not None:
            data["present"] = self.present
        if self.since is not None:
            data["since"] = write_time(self.since)
        return data

    @classmethod
    def from_dict(cls, data: dict) -> Booking:
        guests = []
        if data.get("guest_name"):
            present = data.get("guest_present")
            guests.append(Guest(str(data["guest_name"]), str(data.get("guest_diet", "none")),
                                [str(a) for a in data.get("guest_allergies", [])],
                                present if isinstance(present, bool) else None))
            for g in data.get("more_guests", []):
                guests.append(Guest(str(g["name"]), str(g.get("diet", "none")),
                                    [str(a) for a in g.get("allergies", [])],
                                    g["present"] if isinstance(g.get("present"), bool) else None))
        return cls(int(data["member_id"]), guests, data.get("bed", True) is not False,
                   {int(k): str(v) for k, v in (data.get("answers") or {}).items()},
                   data["present"] if isinstance(data.get("present"), bool) else None,
                   read_time(data["since"]) if data.get("since") else None)


def kit_key(name: str) -> str:
    """Two names are the same item when they differ only in capitals and spaces at either end."""
    return name.strip().casefold()


@dataclass
class Duty:
    """A job on a trip, such as washing up: `people` are wanted, and `done_by` are who is down for it, in order."""

    name: str
    people: int
    done_by: list[int] = field(default_factory=list)

    @property
    def key(self) -> str:
        return kit_key(self.name)

    @property
    def free(self) -> int:
        return max(0, self.people - len(self.done_by))

    def to_dict(self) -> dict:
        return {"name": self.name, "people": self.people, "done_by": list(self.done_by)}

    @classmethod
    def from_dict(cls, data: dict) -> Duty:
        return cls(str(data["name"]), int(data["people"]), [int(i) for i in data.get("done_by") or []])


@dataclass
class KitItem:
    """Something the club lends on a trip: `count` of it, and who has how many (`taken`)."""

    name: str
    count: int
    taken: dict[int, int] = field(default_factory=dict)  # member id -> how many they have
    returned: dict[int, int] = field(default_factory=dict)  # member id -> how many they brought back
    lost: dict[int, int] = field(default_factory=dict)  # member id -> how many will not come back

    def out(self, member_id: int) -> int:
        """What the member still has out, once the trip has started."""
        return max(0, self.taken.get(member_id, 0) - self.returned.get(member_id, 0) - self.lost.get(member_id, 0))

    @property
    def key(self) -> str:
        return kit_key(self.name)

    @property
    def free(self) -> int:
        return self.count - sum(self.taken.values())

    def to_dict(self) -> dict:
        return {"name": self.name, "count": self.count,
                "taken": [{"member_id": member_id, "count": number} for member_id, number in self.taken.items()],
                "returned": [{"member_id": member_id, "count": number} for member_id, number in self.returned.items()],
                "lost": [{"member_id": member_id, "count": number} for member_id, number in self.lost.items()]}

    @classmethod
    def from_dict(cls, data: dict) -> KitItem:
        return cls(str(data["name"]), int(data["count"]),
                   {int(item["member_id"]): int(item["count"]) for item in data.get("taken", [])},
                   {int(item["member_id"]): int(item["count"]) for item in data.get("returned") or []},
                   {int(item["member_id"]): int(item["count"]) for item in data.get("lost") or []})


@dataclass
class Car:
    """A lift offered on a trip: `seats` for others, and who has how many (`riders`, in the order taken)."""

    id: int
    driver_id: int
    origin: str
    leaves_at: datetime
    seats: int
    riders: dict[int, int] = field(default_factory=dict)  # member id -> seats they take (2 with a guest)
    fuel_cost_id: int | None = None  # the cost made for this car's petrol, if any (it may since be deleted)

    @property
    def free(self) -> int:
        return self.seats - sum(self.riders.values())

    def to_dict(self) -> dict:
        return {"id": self.id, "driver_id": self.driver_id, "from": self.origin,
                "leaves_at": write_time(self.leaves_at), "seats": self.seats,
                "riders": [{"member_id": member_id, "seats": seats} for member_id, seats in self.riders.items()],
                "fuel_cost_id": self.fuel_cost_id}

    @classmethod
    def from_dict(cls, data: dict) -> Car:
        fuel = data.get("fuel_cost_id")
        return cls(int(data["id"]), int(data["driver_id"]), str(data["from"]), read_time(data["leaves_at"]),
                   int(data["seats"]), {int(r["member_id"]): int(r["seats"]) for r in data.get("riders", [])},
                   None if fuel is None else int(fuel))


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
class Give:
    """A going member's place, offered to another member who is not going. Older offers come first."""

    giver: int
    to: int

    def to_dict(self) -> dict:
        return {"giver": self.giver, "to": self.to}

    @classmethod
    def from_dict(cls, data: dict) -> Give:
        return cls(int(data["giver"]), int(data["to"]))


@dataclass
class TripMessage:
    """A message an organiser or the leader sent to those going, those waiting, or both."""

    id: int
    at: datetime
    from_id: int
    to: str  # going, waiting or everyone
    text: str

    def to_dict(self) -> dict:
        return {"id": self.id, "at": write_time(self.at), "from_id": self.from_id, "to": self.to,
                "text": self.text}

    @classmethod
    def from_dict(cls, data: dict) -> TripMessage:
        return cls(int(data["id"]), read_time(data["at"]), int(data["from_id"]), str(data["to"]), str(data["text"]))


@dataclass
class Question:
    """A question asked of those who book: free answer when `choices` is None."""

    id: int
    text: str
    choices: list[str] | None = None
    required: bool = False

    def to_dict(self) -> dict:
        return {"id": self.id, "text": self.text,
                "choices": None if self.choices is None else list(self.choices), "required": self.required}

    @classmethod
    def from_dict(cls, data: dict) -> Question:
        choices = data.get("choices")
        return cls(int(data["id"]), str(data["text"]), None if choices is None else [str(c) for c in choices],
                   bool(data.get("required", False)))


@dataclass
class Feedback:
    member_id: int
    stars: int
    comment: str
    at: datetime

    def to_dict(self) -> dict:
        return {"member_id": self.member_id, "stars": self.stars, "comment": self.comment,
                "at": write_time(self.at)}

    @classmethod
    def from_dict(cls, data: dict) -> Feedback:
        return cls(int(data["member_id"]), int(data["stars"]), str(data.get("comment") or ""),
                   read_time(data["at"]))


@dataclass
class BoardNotice:
    """A notice on a trip's board. Taken down while replies to it remain, it keeps its place with no text or writer."""

    id: int
    at: datetime
    writer_id: int | None
    text: str | None
    reply_to: int | None = None
    removed: bool = False

    def to_dict(self) -> dict:
        return {"id": self.id, "at": write_time(self.at), "writer_id": self.writer_id, "text": self.text,
                "reply_to": self.reply_to, "removed": self.removed}

    @classmethod
    def from_dict(cls, data: dict) -> BoardNotice:
        removed = data.get("removed") is True
        return cls(int(data["id"]), read_time(data["at"]),
                   None if removed or data.get("writer_id") is None else int(data["writer_id"]),
                   None if removed else str(data["text"]),
                   None if data.get("reply_to") is None else int(data["reply_to"]), removed)


# Trip details that are a day (YYYY-MM-DD). A copy of a trip carries each of them along; a new one goes here.
DATE_DETAILS = ("opens_on", "answers_by", "deposit_by", "decide_by")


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
    reminded_due: dict[int, datetime] = field(default_factory=dict)  # when each sent reminder was due
    joining_noted: list[int] = field(default_factory=list)  # members given the joining note
    kit_late_told: list[int] = field(default_factory=list)  # members looked at for the late-kit mail, once each
    leader_thanked: bool = False  # the leader has had the thanks mail for this trip
    missing_noted: list[int] = field(default_factory=list)  # members given the automatic mail of what is missing
    missing_asked: dict[int, datetime] = field(default_factory=dict)  # when each member last had such a mail
    empty_place_alert_sent: bool = False
    reminder_round_done: bool = False
    hut: Hut | None = None
    meeting_point: str = ""
    rooms_held: bool = False        # members are not shown or mailed the room plan
    reserve_limit: int | None = None  # most bookings the waiting list takes; None for no limit
    # (going, waiting) as they stood when the trip was cancelled, for putting it back on
    booked_at_cancel: tuple[list[Booking], list[Booking]] | None = None
    trip_sheet_sent: bool = False
    time_set_at: datetime | None = None  # when it was created or last moved; None if not known
    leader_id: int | None = None  # the member leading it; always one of those going, unless cancelled
    leader_extra: bool = False  # the leader is going but takes none of the trip's places
    grade: str | None = None  # easy, moderate or hard
    distance_km: float | None = None  # above 0, up to 100, one figure after the point
    kit: list[KitItem] = field(default_factory=list)  # what the club lends on this trip
    # who had what (item key -> member id -> count) when the trip was cancelled, for putting it back on
    kit_at_cancel: dict[str, dict[int, int]] | None = None
    duties: list[Duty] = field(default_factory=list)  # jobs on the trip, in order
    # members who had kit, a lift or a duty freed when the trip was cancelled; told so when it is restored
    freed_at_cancel: list[int] = field(default_factory=list)
    messages: list[TripMessage] = field(default_factory=list)  # sent to the trip's people, oldest first
    cars: list[Car] = field(default_factory=list)  # lifts offered, in the order added
    next_car_id: int = 1
    questions: list[Question] = field(default_factory=list)  # asked when people book
    next_question_id: int = 1  # a number is never used twice on a trip
    answers_by: str | None = None  # YYYY-MM-DD: the last day members can answer
    deposit_pence: int | None = None  # asked of each person up front; None: no deposit
    deposit_by: str | None = None  # YYYY-MM-DD: the last day for paying the deposit
    deposit_told: list[int] = field(default_factory=list)  # members written to about a late deposit
    opens_on: str | None = None  # YYYY-MM-DD: the first day members can sign up; None: open from the start
    watchers: list[int] = field(default_factory=list)  # members who asked to be told when it opens
    needs_at_least: int | None = None  # people (guests too) needed to go ahead; None: no minimum
    decide_by: str | None = None  # YYYY-MM-DD: when the day is over, a trip short of people is dealt with
    cancel_if_short: bool = False  # cancel the trip then, as well as telling its contacts
    headcount_decided: bool = False  # the check for this `decide_by` has been made
    places_kept: int = 0  # places held back: part of `places`, but free for nobody until given or lowered
    needs_trips: int = 0  # walks a member must have done to sign up; 0 for none
    needs_trips_grade: str | None = None  # the least grade those walks may be
    series_id: int | None = None  # the id of the first trip of the series this trip was made in; None: in none
    feedback: list[Feedback] = field(default_factory=list)  # how it was, one answer a member, oldest first
    days: int = 1  # how many days it lasts, from 1 to 30
    budget_pence: int | None = None  # what it should cost each person; None: no budget
    over_budget_told: bool = False  # the over-budget mail has gone and the trip has been over since
    signups_closed: bool = False  # an organiser or the leader has shut the door by hand
    closed_reason: str | None = None  # why, when given; only ever set while `signups_closed`
    timezone: str | None = None  # the trip's own time zone: its date and clock are read there
    gives: list[Give] = field(default_factory=list)  # places offered by those going, oldest first
    board: list[BoardNotice] = field(default_factory=list)  # the notice board, oldest first
    next_board_id: int = 1  # a notice's number is never used twice on a trip
    board_tell: list[int] = field(default_factory=list)  # booked members who asked for each new notice by mail
    # members who dropped out and for whom kit, a car, a seat or duties are kept until then (member id -> time)
    kept: dict[int, datetime] = field(default_factory=dict)

    def date_zone(self, fallback: tzinfo) -> tzinfo:
        """Whose calendar the trip's date is on: its own time zone, or else `fallback`."""
        return ZoneInfo(self.timezone) if self.timezone else fallback

    def question(self, question_id: int) -> Question | None:
        return next((q for q in self.questions if q.id == question_id), None)

    def every_booking(self) -> list[Booking]:
        """Bookings now, and those a cancelled trip remembers for being put back on."""
        found = self.going + self.waiting
        if self.booked_at_cancel is not None:
            found += self.booked_at_cancel[0] + self.booked_at_cancel[1]
        return found

    def has_started(self, now: datetime) -> bool:
        return now >= self.starts_at

    def is_open(self, now: datetime) -> bool:
        """Open for sign-ups and changes to who is going: not cancelled, not started."""
        return not self.cancelled and not self.has_started(now)

    def people_going(self) -> int:
        """Everyone going, the leader and all guests included."""
        return sum(booking.seats for booking in self.going)

    def places_taken(self) -> int:
        """Places used up: people going, less the leader when they lead without taking a place."""
        taken = self.people_going()
        if self.leader_extra and self.leader_id is not None and self.is_going(self.leader_id):
            taken -= 1
        return taken

    def free_places(self) -> int:
        return max(0, self.places - self.places_taken() - self.places_kept)

    def bedded(self) -> list[Booking]:
        """Those going who need a bed: the only ones the trip's rooms know of."""
        return [booking for booking in self.going if booking.bed]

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

    def car(self, car_id: int) -> Car | None:
        return next((car for car in self.cars if car.id == car_id), None)

    def car_of_rider(self, member_id: int) -> Car | None:
        return next((car for car in self.cars if member_id in car.riders), None)

    def kit_item(self, name: str) -> KitItem | None:
        wanted = kit_key(name)
        return next((item for item in self.kit if item.key == wanted), None)

    def kit_held_by(self, member_id: int) -> int:
        return sum(item.taken.get(member_id, 0) for item in self.kit)

    def free_kit_of(self, member_id: int) -> None:
        """Whatever this member (and their guest) had taken goes back to the trip."""
        for item in self.kit:
            item.taken.pop(member_id, None)
            item.returned.pop(member_id, None)
            item.lost.pop(member_id, None)

    def free_duties_of(self, member_id: int) -> None:
        for duty in self.duties:
            if member_id in duty.done_by:
                duty.done_by.remove(member_id)

    def has_things(self, member_id: int) -> bool:
        """Whether the member has kit, a duty, a car or a seat in a car on this trip."""
        return (self.kit_held_by(member_id) > 0
                or any(member_id in duty.done_by for duty in self.duties)
                or any(car.driver_id == member_id or member_id in car.riders for car in self.cars))

    def kept_until(self, member_id: int) -> datetime | None:
        """Until when what the member had is kept for them, if they are not going and something is."""
        return None if self.is_going(member_id) else self.kept.get(member_id)

    def remove_booking(self, booking: Booking, keep_until: datetime | None = None) -> None:
        if booking in self.going:
            self.going.remove(booking)
            if keep_until is not None and self.has_things(booking.member_id):
                self.kept[booking.member_id] = keep_until
            else:
                self.free_kit_of(booking.member_id)
                self.free_duties_of(booking.member_id)
        else:
            self.waiting.remove(booking)
        if self.booking_of(booking.member_id) is None:  # a request for the board's mail ends with the booking
            self.board_tell = [m for m in self.board_tell if m != booking.member_id]

    def board_notice(self, notice_id: int) -> BoardNotice | None:
        return next((item for item in self.board if item.id == notice_id), None)

    def to_dict(self, keep_reminder_marks: bool = True) -> dict:
        data = {
            "id": self.id, "title": self.title, "starts_at": write_time(self.starts_at),
            "places": self.places, "created_by": self.created_by, "contacts": list(self.contacts),
            "cancelled": self.cancelled,
            "going": [booking.to_dict() for booking in self.going],
            "waiting": [booking.to_dict() for booking in self.waiting],
            "offer": self.offer.to_dict() if self.offer else None,
            "reminded": list(self.reminded) if keep_reminder_marks else [],
            "reminded_due": {str(member_id): write_time(due)
                             for member_id, due in self.reminded_due.items()} if keep_reminder_marks else {},
            "joining_noted": list(self.joining_noted) if keep_reminder_marks else [],
            "kit_late_told": list(self.kit_late_told),
            "missing_noted": list(self.missing_noted),
            "leader_thanked": self.leader_thanked,
            "missing_asked": {str(m): write_time(at) for m, at in self.missing_asked.items()},
            "empty_place_alert_sent": self.empty_place_alert_sent,
            "reminder_round_done": self.reminder_round_done,
            "hut": self.hut.to_dict() if self.hut else None,
            "meeting_point": self.meeting_point,
            "timezone": self.timezone,
            "rooms_held": self.rooms_held,
            "reserve_limit": self.reserve_limit,
            "leader_id": self.leader_id,
            "leader_extra": self.leader_extra,
            "grade": self.grade,
            "distance_km": self.distance_km,
            "kit": [item.to_dict() for item in self.kit],
            "duties": [duty.to_dict() for duty in self.duties],
            "messages": [message.to_dict() for message in self.messages],
            "cars": [car.to_dict() for car in self.cars],
            "next_car_id": self.next_car_id,
            "questions": [question.to_dict() for question in self.questions],
            "next_question_id": self.next_question_id,
            "answers_by": self.answers_by,
            "deposit_pence": self.deposit_pence,
            "deposit_by": self.deposit_by,
            "deposit_told": list(self.deposit_told),
            "budget_pence": self.budget_pence,
            "over_budget_told": self.over_budget_told,
            "opens_on": self.opens_on,
            "watchers": list(self.watchers),
            "places_kept": self.places_kept,
            "needs_at_least": self.needs_at_least,
            "decide_by": self.decide_by,
            "cancel_if_short": self.cancel_if_short,
            "headcount_decided": self.headcount_decided,
            "series": self.series_id,
            "needs_trips": self.needs_trips,
            "needs_trips_grade": self.needs_trips_grade,
            "feedback": [item.to_dict() for item in self.feedback],
            "days": self.days,
            "board": [item.to_dict() for item in self.board],
            "next_board_id": self.next_board_id,
            "board_tell": list(self.board_tell),
            "signups_closed": self.signups_closed,
            "closed_reason": self.closed_reason if self.signups_closed else None,
        }
        if self.kit_at_cancel is not None:
            data["kit_at_cancel"] = {key: [{"member_id": m, "count": n} for m, n in taken.items()]
                                     for key, taken in self.kit_at_cancel.items()}
        if self.booked_at_cancel is not None:
            going, waiting = self.booked_at_cancel
            data["booked_at_cancel"] = {"going": [booking.to_dict() for booking in going],
                                        "waiting": [booking.to_dict() for booking in waiting]}
        if self.freed_at_cancel:
            data["freed_at_cancel"] = list(self.freed_at_cancel)
        if self.gives:
            data["gives"] = [give.to_dict() for give in self.gives]
        data["kept"] = [{"member_id": m, "until": write_time(until)} for m, until in self.kept.items()]
        if self.trip_sheet_sent:
            data["trip_sheet_sent"] = True
        if self.time_set_at is not None:
            data["time_set_at"] = write_time(self.time_set_at)
        return data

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
            reminded_due={int(member_id): read_time(due)
                          for member_id, due in data.get("reminded_due", {}).items()},
            joining_noted=[int(member_id) for member_id in data.get("joining_noted") or []],
            kit_late_told=[int(member_id) for member_id in data.get("kit_late_told") or []],
            missing_noted=[int(member_id) for member_id in data.get("missing_noted") or []],
            leader_thanked=data.get("leader_thanked") is True,
            missing_asked={int(m): read_time(at) for m, at in (data.get("missing_asked") or {}).items()},
            empty_place_alert_sent=bool(data.get("empty_place_alert_sent", False)),
            reminder_round_done=bool(data.get("reminder_round_done", False)),
            hut=Hut.from_dict(data["hut"]) if data.get("hut") else None,
            meeting_point=str(data.get("meeting_point", "")),
            timezone=_read_trip_zone(data.get("timezone")),
            rooms_held=bool(data.get("rooms_held", False)),
            reserve_limit=None if data.get("reserve_limit") is None else int(data["reserve_limit"]),
            booked_at_cancel=tuple([Booking.from_dict(item) for item in data["booked_at_cancel"][name]]
                                   for name in ("going", "waiting")) if data.get("booked_at_cancel") else None,
            trip_sheet_sent=bool(data.get("trip_sheet_sent", False)),
            time_set_at=read_time(data["time_set_at"]) if data.get("time_set_at") else None,
            places_kept=int(data.get("places_kept") or 0),
            leader_id=None if data.get("leader_id") is None else int(data["leader_id"]),
            leader_extra=data.get("leader_extra") is True,
            grade=data.get("grade") or None,
            distance_km=data.get("distance_km"),
            kit=[KitItem.from_dict(item) for item in data.get("kit") or []],
            kit_at_cancel={key: {int(i["member_id"]): int(i["count"]) for i in taken}
                           for key, taken in data["kit_at_cancel"].items()}
            if data.get("kit_at_cancel") is not None else None,
            duties=[Duty.from_dict(item) for item in data.get("duties") or []],
            freed_at_cancel=[int(member_id) for member_id in data.get("freed_at_cancel") or []],
            messages=[TripMessage.from_dict(item) for item in data.get("messages") or []],
            cars=[Car.from_dict(item) for item in data.get("cars") or []],
            next_car_id=max(int(data.get("next_car_id") or 1),
                            1 + max((int(item["id"]) for item in data.get("cars") or []), default=0)),
            questions=[Question.from_dict(item) for item in data.get("questions") or []],
            next_question_id=max(int(data.get("next_question_id") or 1),
                                 1 + max((int(item["id"]) for item in data.get("questions") or []), default=0)),
            answers_by=data.get("answers_by") or None,
            deposit_pence=None if data.get("deposit_pence") is None else int(data["deposit_pence"]),
            deposit_by=data.get("deposit_by") or None,
            deposit_told=[int(member_id) for member_id in data.get("deposit_told") or []],
            budget_pence=None if data.get("budget_pence") is None else int(data["budget_pence"]),
            over_budget_told=bool(data.get("over_budget_told", False)),
            opens_on=data.get("opens_on") or None,
            watchers=[int(member_id) for member_id in data.get("watchers") or []],
            needs_at_least=None if data.get("needs_at_least") is None else int(data["needs_at_least"]),
            decide_by=data.get("decide_by") or None,
            cancel_if_short=bool(data.get("cancel_if_short", False)),
            headcount_decided=bool(data.get("headcount_decided", False)),
            series_id=None if data.get("series") is None else int(data["series"]),
            needs_trips=int(data.get("needs_trips") or 0),
            needs_trips_grade=data.get("needs_trips_grade") or None,
            feedback=[Feedback.from_dict(item) for item in data.get("feedback") or []],
            days=int(data.get("days") or 1),
            signups_closed=data.get("signups_closed") is True,
            closed_reason=(data.get("closed_reason") or None) if data.get("signups_closed") is True else None,
            gives=[Give.from_dict(item) for item in data.get("gives") or []],
            board=[BoardNotice.from_dict(item) for item in data.get("board") or []],
            next_board_id=max(int(data.get("next_board_id") or 1),
                              1 + max((int(item["id"]) for item in data.get("board") or []), default=0)),
            board_tell=[int(member_id) for member_id in data.get("board_tell") or []],
            kept={int(item["member_id"]): read_time(item["until"]) for item in data.get("kept") or []},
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
    # doubles merged away -> the addresses they had, kept only so that they can still be forgotten
    merged_away: dict[int, list[str]] = field(default_factory=dict)
    # trips deleted for good: {"id", "title", "starts_at", "deleted_at", "deleted_by"}, oldest deletion first
    deleted_trips: list[dict] = field(default_factory=list)
    # mail written to members (Change 86): {"id", "member_id", "at", "kind", "trip_id", "subject", "body",
    # "sent", "reply_to"}; `mail_seq` is the last id given, so that an id is never used twice
    mailbox: list[dict] = field(default_factory=list)
    mail_seq: int = 0
    polls: dict[int, Poll] = field(default_factory=dict)  # Change 88: which day suits you?
    poll_gone: int = 0  # the highest number a deleted poll had; a number is never used twice

    def next_poll_id(self) -> int:
        return max(max(self.polls, default=0), self.poll_gone) + 1

    def next_member_id(self) -> int:
        return max(self.members, default=0) + 1

    def next_trip_id(self) -> int:
        gone = max((item["id"] for item in self.deleted_trips), default=0)  # a number is never used twice
        return max(max(self.trips, default=0), gone) + 1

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
            "merged_away": {str(member_id): list(addresses) for member_id, addresses in self.merged_away.items()},
            "deleted_trips": [dict(item) for item in self.deleted_trips],
            "mailbox": [dict(item) for item in self.mailbox],
            "mail_seq": self.mail_seq,
            "polls": [poll.to_dict() for poll in self.polls.values()],
            "poll_gone": self.poll_gone,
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
            merged_away={int(k): [str(a) for a in v] for k, v in (data.get("merged_away") or {}).items()},
            deleted_trips=[_read_deleted(item) for item in data.get("deleted_trips") or []],
            mailbox=[dict(item) for item in data.get("mailbox") or []],
            mail_seq=max([int(data.get("mail_seq") or 0), *(int(i["id"]) for i in data.get("mailbox") or [])]),
            polls={poll.id: poll for poll in (Poll.from_dict(item) for item in data.get("polls") or [])},
            poll_gone=int(data.get("poll_gone") or 0),
        )
