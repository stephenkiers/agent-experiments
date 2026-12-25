"""What the club keeps: members, trips, bookings, offers, the organiser log and failed mail.

A *booking* is one member, with no guest or one named guest. A *place* is one seat: a booking with
a guest takes two. A member holds at most one booking per trip. A trip keeps its
bookings in two ordered lists: `going` and `waiting` (first come, first served).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import datetime

from .cabin_records import Hut
from .cars import Car
from .clock import read_time, write_time
from .meal_records import Diet, TripMeals
from .ledger import Ledger

# The two kinds of offer for a free place nobody was given automatically.
HELD_FOR_ONE = "held"         # held for one waiting pair for a set time
FIRST_TO_ACCEPT = "open"      # last hours before the trip, everyone waiting is asked
TOLD_FIRST = "told"           # the first waiting was told


FORMER_MEMBER = "Former member"


def _read_emergency(value: object) -> dict | None:
    if not isinstance(value, dict):
        return None
    return {"name": str(value.get("name", "")), "phone": str(value.get("phone", ""))}


@dataclass
class Member:
    id: int
    email: str
    entered_name: str          # the name as it was entered; `name` is what the club shows
    phone: str
    organiser: bool
    active: bool = True
    timezone: str | None = None
    known_as: str | None = None
    emergency: dict | None = None   # {"name", "phone"}: shown to nobody but the member and organisers
    former_emails: list[str] = field(default_factory=list)   # addresses they had before
    forgotten: bool = False         # everything personal was deleted at their request
    second_email: str | None = None  # a second address: every mail to the member goes to both
    away: list = field(default_factory=list)   # [{"from", "to"}] days away, both included
    own_copies: bool = True        # mailed about what they do themselves

    @property
    def name(self) -> str:
        """The full name as the club shows it: `known_as` takes the place of the first word."""
        if self.forgotten:
            return FORMER_MEMBER
        if not self.known_as:
            return self.entered_name
        words = self.entered_name.split()
        return " ".join([self.known_as] + words[1:])

    @name.setter
    def name(self, value: str) -> None:
        self.entered_name = value

    @property
    def short_name(self) -> str:
        """'Mary O.' for 'Mary O'Brien'; a one-word name is shown whole."""
        if self.forgotten:
            return FORMER_MEMBER
        words = self.name.split()
        if len(words) < 2:
            return self.name.strip()
        return f"{words[0]} {words[-1][0]}."

    def to_dict(self) -> dict:
        return {"id": self.id, "email": self.email, "name": self.entered_name, "phone": self.phone,
                "organiser": self.organiser, "active": self.active, "timezone": self.timezone,
                "known_as": self.known_as, "emergency": dict(self.emergency) if self.emergency else None,
                "former_emails": list(self.former_emails), "forgotten": self.forgotten,
                "second_email": self.second_email, "away": [dict(a) for a in self.away],
                "own_copies": self.own_copies}

    @classmethod
    def from_dict(cls, data: dict) -> Member:
        return cls(int(data["id"]), str(data["email"]), str(data["name"]), str(data.get("phone", "")),
                   bool(data["organiser"]), bool(data.get("active", True)),
                   data.get("timezone") or None, data.get("known_as") or None,
                   _read_emergency(data.get("emergency")),
                   [str(e) for e in data.get("former_emails") or []], bool(data.get("forgotten", False)),
                   str(data["second_email"]) if data.get("second_email") else None,
                   [{"from": str(a["from"]), "to": str(a["to"])} for a in data.get("away") or []],
                   data.get("own_copies", True) is not False)


@dataclass
class Guest:
    name: str
    diet: str = "none"
    allergies: list[str] = field(default_factory=list)
    absent: bool = False    # the member is present, but not this guest

    def to_dict(self) -> dict:
        return {"name": self.name, "diet": self.diet, "allergies": list(self.allergies), "absent": self.absent}

    @classmethod
    def from_dict(cls, data: dict) -> Guest:
        return cls(str(data["name"]), str(data.get("diet") or "none"), [str(a) for a in data.get("allergies") or []],
                   bool(data.get("absent", False)))


@dataclass
class Booking:
    member_id: int
    guests: list[Guest] = field(default_factory=list)
    bed: bool = True      # False: needs no bed (a guest included), so rooms ignore this booking
    present: bool | None = None   # the register: True turned up, False did not, None unmarked
    since: datetime | None = None  # when they joined the waiting list (None: never waited, or unknown)

    @property
    def seats(self) -> int:
        return 1 + len(self.guests)

    @property
    def guest_name(self) -> str | None:
        """The guests' names joined with " + ", or None with no guest."""
        return " + ".join(g.name for g in self.guests) or None

    @property
    def guest_names(self) -> list[str]:
        return [g.name for g in self.guests]

    @property
    def guest_details(self) -> list[dict]:
        return [{"name": g.name, "diet": g.diet, "allergies": list(g.allergies)} for g in self.guests]

    @property
    def guest_diet(self) -> str:
        return self.guests[0].diet if self.guests else "none"

    @property
    def guest_allergies(self) -> list[str]:
        return list(self.guests[0].allergies) if self.guests else []

    @property
    def guest_absent(self) -> bool:
        return bool(self.guests) and all(g.absent for g in self.guests)

    @guest_absent.setter
    def guest_absent(self, value: bool) -> None:
        for guest in self.guests:
            guest.absent = value

    def guest_named(self, name: str) -> Guest | None:
        for guest in self.guests:
            if guest.name.strip().lower() == name.strip().lower():
                return guest
        return None

    def to_dict(self) -> dict:
        return {"member_id": self.member_id, "guests": [g.to_dict() for g in self.guests],
                "guest_name": self.guest_name,
                "guest_diet": self.guest_diet, "guest_allergies": self.guest_allergies, "bed": self.bed,
                "present": self.present, "guest_absent": self.guest_absent,
                "since": write_time(self.since) if self.since else None}

    @classmethod
    def from_dict(cls, data: dict) -> Booking:
        if "guests" in data:
            guests = [Guest.from_dict(g) for g in data["guests"] or []]
        elif data.get("guest_name"):
            guests = [Guest(str(data["guest_name"]), str(data.get("guest_diet") or "none"),
                            [str(a) for a in data.get("guest_allergies") or []],
                            bool(data.get("guest_absent", False)))]
        else:
            guests = []
        return cls(int(data["member_id"]), guests, bool(data.get("bed", True)), data.get("present"),
                   read_time(data["since"]) if data.get("since") else None)

    def drop_guest(self, name: str | None = None) -> None:
        """Take off one guest by name, or all of them."""
        if name is None:
            self.guests = []
        else:
            self.guests = [g for g in self.guests if g.name.strip().lower() != name.strip().lower()]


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
    meeting_point: str = ""
    reserve_limit: int | None = None
    sheet_sent: bool = False
    leader_id: int | None = None
    grade: str | None = None
    distance_km: float | None = None
    places_kept: int = 0
    needs_trips: int = 0
    duties: list[dict] = field(default_factory=list)   # {name, people, done_by: [member ids]}
    days: int = 1
    feedback: list[dict] = field(default_factory=list)   # {member_id, stars, comment, at}, oldest first
    needs_trips_grade: str | None = None
    series: int | None = None
    needs_at_least: int | None = None
    decide_by: str | None = None
    cancel_if_short: bool = False
    leader_extra: bool = False     # the leader is going but takes none of the places
    short_decided: bool = False
    gives: list[dict] = field(default_factory=list)   # [{"from", "to"}]: places offered, oldest first
    freed_on_cancel: list[int] = field(default_factory=list)   # who lost kit, lift or duties when cancelled
    kit: list[dict] = field(default_factory=list)            # [{"name", "count"}]
    kit_taken: dict[str, dict[int, int]] = field(default_factory=dict)  # lower-cased name -> member id -> count
    kit_returned: dict[str, dict[int, int]] = field(default_factory=dict)  # brought back, same shape
    kit_lost: dict[str, dict[int, int]] = field(default_factory=dict)      # will not come back, same shape
    kit_late_told: list[int] = field(default_factory=list)   # members mailed that kit is still out
    leader_thanked: bool = False   # the leader has had the thank-you mail
    kept: dict[int, datetime] = field(default_factory=dict)   # dropped out: kit, lifts, duties kept until then
    messages: list[dict] = field(default_factory=list)   # {id, at, from_id, to, text}
    board: list[dict] = field(default_factory=list)      # notices: {id, at, member_id, text, reply_to}
    board_made: int = 0
    board_tell: list[int] = field(default_factory=list)  # who wants each new notice by mail
    cars: list[Car] = field(default_factory=list)
    cars_made: int = 0
    questions: list[dict] = field(default_factory=list)   # {id, text, choices, required}
    questions_made: int = 0
    answers_by: str | None = None
    deposit_pence: int | None = None
    deposit_by: str | None = None
    budget_pence: int | None = None      # what it should cost each person
    over_budget_told: bool = False       # the contacts have been told it is over, and it has been over since
    opens_on: str | None = None          # the first day members can sign up, YYYY-MM-DD
    watchers: list[int] = field(default_factory=list)   # members who asked to be told when sign-ups open
    signups_closed: bool = False         # closed by hand: nobody new comes on, going or waiting
    closed_reason: str | None = None
    timezone: str | None = None          # the trip's own time zone, e.g. Asia/Bishkek
    note_sent: list[int] = field(default_factory=list)   # who has had the joining note
    deposit_told: list[int] = field(default_factory=list)
    missing_asked: dict[int, str] = field(default_factory=dict)   # member id -> when last asked for what is missing
    missing_timed: list[int] = field(default_factory=list)   # who has been through the timed mail
    answers: dict[int, dict[int, str]] = field(default_factory=dict)   # member id -> question id -> answer

    def kept_until(self, member_id: int) -> datetime | None:
        """Until when things are kept for somebody who is not going, or None."""
        if self.is_going(member_id):
            return None
        return self.kept.get(member_id)

    def kit_key(self, name: str) -> str:
        return name.strip().lower()

    def kit_taken_total(self, name: str) -> int:
        return sum(self.kit_taken.get(self.kit_key(name), {}).values())

    def kit_free(self, item: dict) -> int:
        return item["count"] - self.kit_taken_total(item["name"])

    def has_started(self, now: datetime) -> bool:
        return now >= self.starts_at

    def is_open(self, now: datetime) -> bool:
        """Open for sign-ups and changes to who is going: not cancelled, not started."""
        return not self.cancelled and not self.has_started(now)

    def people_going(self) -> int:
        """Everybody going, the leader and all guests included."""
        return sum(booking.seats for booking in self.going)

    def places_taken(self) -> int:
        """People going who take a place: not the leader, where the leader takes none."""
        return self.people_going() - (1 if self.leader_extra and self.leader_id is not None
                                      and self.is_going(self.leader_id) else 0)

    def free_places(self) -> int:
        """Places neither taken nor kept back."""
        return max(0, self.places - self.places_taken() - self.places_kept)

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
            "places": self.places, "places_kept": self.places_kept,
            "feedback": [dict(e) for e in self.feedback],
            "duties": [{"name": d["name"], "people": d["people"], "done_by": list(d["done_by"])}
                       for d in self.duties],
            "days": self.days,
            "needs_trips": self.needs_trips, "needs_trips_grade": self.needs_trips_grade,
            "series": self.series, "needs_at_least": self.needs_at_least, "decide_by": self.decide_by,
            "cancel_if_short": self.cancel_if_short, "leader_extra": self.leader_extra, "short_decided": self.short_decided, "freed_on_cancel": list(self.freed_on_cancel),
            "gives": [dict(g) for g in self.gives], "created_by": self.created_by,
            "contacts": list(self.contacts),
            "cancelled": self.cancelled,
            "going": [booking.to_dict() for booking in self.going],
            "waiting": [booking.to_dict() for booking in self.waiting],
            "offer": self.offer.to_dict() if self.offer else None,
            "reminded": list(self.reminded) if keep_reminder_marks else [],
            "empty_place_alert_sent": self.empty_place_alert_sent,
            "reminder_round_done": self.reminder_round_done,
            "hut": self.hut.to_dict() if self.hut else None,
            "meeting_point": self.meeting_point,
            "reserve_limit": self.reserve_limit,
            "sheet_sent": self.sheet_sent,
            "leader_id": self.leader_id,
            "grade": self.grade,
            "distance_km": self.distance_km,
            "messages": [dict(message) for message in self.messages],
            "board": [dict(notice) for notice in self.board], "board_made": self.board_made,
            "board_tell": list(self.board_tell),
            "cars": [car.to_dict() for car in self.cars], "cars_made": self.cars_made,
            "questions": [{**q, "choices": None if q["choices"] is None else list(q["choices"])}
                          for q in self.questions],
            "deposit_pence": self.deposit_pence, "deposit_by": self.deposit_by,
            "budget_pence": self.budget_pence, "over_budget_told": self.over_budget_told,
            "opens_on": self.opens_on, "watchers": list(self.watchers),
            "signups_closed": self.signups_closed, "closed_reason": self.closed_reason, "timezone": self.timezone,
            "deposit_told": list(self.deposit_told),
            "note_sent": list(self.note_sent), "missing_asked": {str(m): at for m, at in self.missing_asked.items()},
            "missing_timed": list(self.missing_timed), "questions_made": self.questions_made, "answers_by": self.answers_by,
            "answers": {str(member_id): {str(number): reply for number, reply in mine.items()}
                        for member_id, mine in self.answers.items()},
            "kit": [dict(item) for item in self.kit],
            "kit_taken": {key: {str(member_id): count for member_id, count in who.items()}
                          for key, who in self.kit_taken.items()},
            "kit_returned": {key: {str(member_id): count for member_id, count in who.items()}
                             for key, who in self.kit_returned.items()},
            "kit_lost": {key: {str(member_id): count for member_id, count in who.items()}
                         for key, who in self.kit_lost.items()},
            "kit_late_told": list(self.kit_late_told), "leader_thanked": self.leader_thanked,
            "kept": {str(member_id): write_time(until) for member_id, until in self.kept.items()},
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
            meeting_point=str(data.get("meeting_point") or ""),
            reserve_limit=None if data.get("reserve_limit") is None else int(data["reserve_limit"]),
            sheet_sent=bool(data.get("sheet_sent", False)),
            leader_id=None if data.get("leader_id") is None else int(data["leader_id"]),
            grade=data.get("grade") or None,
            distance_km=data.get("distance_km"),
            places_kept=int(data.get("places_kept") or 0),
            needs_trips=int(data.get("needs_trips") or 0),
            days=int(data.get("days") or 1),
            duties=[{"name": str(d["name"]), "people": int(d["people"]),
                     "done_by": [int(m) for m in d.get("done_by") or []]} for d in data.get("duties") or []],
            feedback=[{"member_id": int(e["member_id"]), "stars": int(e["stars"]), "comment": str(e.get("comment") or ""),
                       "at": str(e["at"])} for e in data.get("feedback") or []],
            needs_trips_grade=data.get("needs_trips_grade") or None,
            series=None if data.get("series") is None else int(data["series"]),
            needs_at_least=None if data.get("needs_at_least") is None else int(data["needs_at_least"]),
            decide_by=data.get("decide_by") or None,
            cancel_if_short=bool(data.get("cancel_if_short", False)),
            leader_extra=bool(data.get("leader_extra", False)),
            short_decided=bool(data.get("short_decided", False)),
            freed_on_cancel=[int(m) for m in data.get("freed_on_cancel") or []],
            gives=[{"from": int(g["from"]), "to": int(g["to"])} for g in data.get("gives") or []],
            messages=[dict(message) for message in data.get("messages") or []],
            board=[dict(notice) for notice in data.get("board") or []],
            board_made=int(data.get("board_made") or 0),
            board_tell=[int(m) for m in data.get("board_tell") or []],
            cars=[Car.from_dict(item) for item in data.get("cars") or []],
            cars_made=int(data.get("cars_made") or 0),
            questions=[{"id": int(q["id"]), "text": str(q["text"]), "required": bool(q.get("required")),
                        "choices": None if q.get("choices") is None else [str(c) for c in q["choices"]]}
                       for q in data.get("questions") or []],
            deposit_pence=None if data.get("deposit_pence") is None else int(data["deposit_pence"]),
            deposit_by=data.get("deposit_by") or None,
            budget_pence=data.get("budget_pence") or None,
            over_budget_told=bool(data.get("over_budget_told", False)),
            opens_on=data.get("opens_on") or None,
            watchers=[int(m) for m in data.get("watchers") or []],
            signups_closed=bool(data.get("signups_closed", False)),
            closed_reason=data.get("closed_reason") or None,
            timezone=data.get("timezone") or None,
            deposit_told=[int(m) for m in data.get("deposit_told") or []],
            note_sent=[int(m) for m in data.get("note_sent") or []],
            missing_asked={int(m): str(at) for m, at in (data.get("missing_asked") or {}).items()},
            missing_timed=[int(m) for m in data.get("missing_timed") or []],
            questions_made=int(data.get("questions_made") or 0),
            answers_by=data.get("answers_by") or None,
            answers={int(member_id): {int(number): str(reply) for number, reply in mine.items()}
                     for member_id, mine in (data.get("answers") or {}).items()},
            kit=[{"name": str(item["name"]), "count": int(item["count"])} for item in data.get("kit") or []],
            kit_taken={str(key): {int(member_id): int(count) for member_id, count in who.items()}
                       for key, who in (data.get("kit_taken") or {}).items()},
            kit_returned={str(key): {int(member_id): int(count) for member_id, count in who.items()}
                          for key, who in (data.get("kit_returned") or {}).items()},
            kit_lost={str(key): {int(member_id): int(count) for member_id, count in who.items()}
                      for key, who in (data.get("kit_lost") or {}).items()},
            kit_late_told=[int(m) for m in data.get("kit_late_told") or []],
            leader_thanked=bool(data.get("leader_thanked", False)),
            kept={int(member_id): read_time(until) for member_id, until in (data.get("kept") or {}).items()},
        )


def _read_poll(data: dict) -> dict:
    return {"id": int(data["id"]), "title": str(data["title"]), "closes_on": str(data["closes_on"]),
            "created_by": data.get("created_by"),
            "options": [{"id": int(o["id"]), "starts_at": str(o["starts_at"])} for o in data["options"]],
            "answers": {str(m): {str(o): str(a) for o, a in answers.items() if a is not None}
                        for m, answers in (data.get("answers") or {}).items()},
            "yes_order": {str(o): [int(m) for m in order] for o, order in (data.get("yes_order") or {}).items()},
            "trip_made": bool(data.get("trip_made", False)),
            "trip_id": None if data.get("trip_id") is None else int(data["trip_id"])}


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
    merged_away: list[int] = field(default_factory=list)      # numbers of doubles merged into someone else
    mailbox: list[dict] = field(default_factory=list)         # mail written to members, kept 90 days
    mail_serial: int = 0
    polls: dict[int, dict] = field(default_factory=dict)      # which day suits you? by id
    poll_serial: int = 0
    deleted_trips: list[dict] = field(default_factory=list)   # {id, title, starts_at, deleted_at, deleted_by}, oldest first

    def next_member_id(self) -> int:
        return max([*self.members, *self.merged_away], default=0) + 1

    def next_trip_id(self) -> int:
        return max([*self.trips, *(entry["id"] for entry in self.deleted_trips)], default=0) + 1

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
            "merged_away": list(self.merged_away),
            "deleted_trips": [dict(entry) for entry in self.deleted_trips],
            "mailbox": [dict(entry) for entry in self.mailbox],
            "mail_serial": self.mail_serial,
            "polls": [copy.deepcopy(poll) for poll in self.polls.values()],
            "poll_serial": self.poll_serial,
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
            merged_away=[int(i) for i in data.get("merged_away") or []],
            mailbox=[dict(e) for e in data.get("mailbox") or []],
            polls={int(p["id"]): _read_poll(p) for p in data.get("polls") or []},
            poll_serial=int(data.get("poll_serial") or max([int(p["id"]) for p in data.get("polls") or []], default=0)),
            mail_serial=int(data.get("mail_serial") or max([e["id"] for e in data.get("mailbox") or []], default=0)),
            deleted_trips=[{"id": int(e["id"]), "title": str(e.get("title", "")), "starts_at": str(e.get("starts_at", "")),
                            "deleted_at": str(e.get("deleted_at", "")), "deleted_by": str(e.get("deleted_by", ""))}
                           for e in data.get("deleted_trips") or []],
        )
