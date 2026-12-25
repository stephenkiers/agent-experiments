"""What the club keeps: members, trips, bookings, offers, the organiser log and failed mail.

A *booking* is one member, with no guest or one named guest. A *place* is one seat: a booking with
a guest takes two. A member holds at most one booking per trip. A trip keeps its
bookings in two ordered lists: `going` and `waiting` (first come, first served).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime

from .cabin_records import Hut
from .clock import read_time, write_time
from .meal_records import Diet, TripMeals
from .ledger import Ledger

# The two kinds of offer for a free place nobody was given automatically.
HELD_FOR_ONE = "held"         # held for one waiting pair for a set time
FIRST_TO_ACCEPT = "open"      # last hours before the trip, everyone waiting is asked
TOLD_FIRST = "told"           # the first waiting was told


FORMER = "Former member"


@dataclass
class Member:
    id: int
    email: str
    entered_name: str
    phone: str
    organiser: bool
    active: bool = True
    timezone: str | None = None
    former_emails: list[str] = field(default_factory=list)   # addresses given up; the start-up seed never returns them
    known_as: str | None = None                              # one word used in place of the first word of the name
    emergency: dict | None = None                            # {"name", "phone"}: who to ring; shown to no one else
    forgotten: bool = False                                  # they left and asked us to delete what we hold
    second_email: str | None = None                          # a second address that gets every mail too
    away: list = field(default_factory=list)                 # times away: [{"from", "to"}], days included
    own_copies: bool = True                                  # mailed about what they do themselves too

    @property
    def name(self) -> str:
        """The name the club shows and writes: `known_as` in place of the first word of the name as entered.
        Only `entered_name` is the name as it was typed (the member's own page and the export)."""
        if self.forgotten:
            return FORMER
        if not self.known_as:
            return self.entered_name
        rest = self.entered_name.split()[1:]
        return " ".join([self.known_as, *rest])

    @property
    def short_name(self) -> str:
        """'Mary O.' for 'Mary O'Brien'; a one-word name is shown whole. Every list a member sees and
        every mail that names somebody else takes the name from here."""
        if self.forgotten:
            return FORMER
        words = self.name.split()
        if len(words) < 2:
            return self.name.strip()
        first, last = words[0], words[-1]
        return first + " " + last[0] + "."

    def shown_to(self, viewer: "Member") -> str:
        """The name as `viewer` may see it: in full for an organiser (or oneself), short for anyone else."""
        return self.name if viewer.organiser or viewer.id == self.id else self.short_name

    def to_dict(self) -> dict:
        return {"id": self.id, "email": self.email, "name": self.entered_name, "phone": self.phone,
                "organiser": self.organiser, "active": self.active, "timezone": self.timezone,
                "former_emails": list(self.former_emails), "known_as": self.known_as,
                "emergency": dict(self.emergency) if self.emergency else None, "forgotten": self.forgotten,
                "second_email": self.second_email, "away": [dict(one) for one in self.away],
                "own_copies": self.own_copies}

    @classmethod
    def from_dict(cls, data: dict) -> Member:
        return cls(int(data["id"]), str(data["email"]), str(data["name"]), str(data.get("phone", "")),
                   bool(data["organiser"]), bool(data.get("active", True)),
                   data.get("timezone") or None, [str(e) for e in data.get("former_emails", [])],
                   data.get("known_as") or None,
                   {"name": str(data["emergency"]["name"]), "phone": str(data["emergency"]["phone"])}
                   if data.get("emergency") else None, bool(data.get("forgotten", False)),
                   data.get("second_email") or None,
                   [{"from": str(one["from"]), "to": str(one["to"])} for one in data.get("away", [])],
                   bool(data.get("own_copies", True)))


def new_guest(name: str, diet: str = "none", allergies: list[str] | None = None) -> dict:
    return {"name": name, "diet": diet, "allergies": list(allergies or [])}


@dataclass(init=False)
class Booking:
    """A member and each of their guests (in the order they were added)."""
    member_id: int
    guests: list[dict]                                         # [{"name", "diet", "allergies"}]; "none" is no special diet
    bed: bool                                                  # False: needs no bed, so the rooms ignore the booking
    since: datetime | None                                     # when they joined the waiting list

    def __init__(self, member_id: int, guest_name: str | None = None, guest_diet: str = "none",
                 guest_allergies: list[str] | None = None, bed: bool = True, since: datetime | None = None,
                 guests: list[dict] | None = None):
        self.member_id = member_id
        if guests is not None:
            self.guests = [new_guest(one["name"], one.get("diet", "none"), one.get("allergies")) for one in guests]
        elif guest_name:
            self.guests = [new_guest(guest_name, guest_diet, guest_allergies)]
        else:
            self.guests = []
        self.bed = bed
        self.since = since

    @property
    def guest_name(self) -> str | None:
        """All the guests' names with ` + ` between them, or None."""
        return " + ".join(one["name"] for one in self.guests) or None

    @guest_name.setter
    def guest_name(self, value: str | None) -> None:
        if not value:
            self.guests = []
        elif self.guests:
            self.guests[0]["name"] = value
        else:
            self.guests = [new_guest(value)]

    @property
    def guest_diet(self) -> str:
        return self.guests[0]["diet"] if self.guests else "none"

    @guest_diet.setter
    def guest_diet(self, value: str) -> None:
        if self.guests:
            self.guests[0]["diet"] = value

    @property
    def guest_allergies(self) -> list[str]:
        return self.guests[0]["allergies"] if self.guests else []

    @guest_allergies.setter
    def guest_allergies(self, value: list[str]) -> None:
        if self.guests:
            self.guests[0]["allergies"] = list(value)

    @property
    def names(self) -> list[str]:
        return [one["name"] for one in self.guests]

    @property
    def details(self) -> list[dict]:
        return [{"name": one["name"], "diet": one["diet"], "allergies": list(one["allergies"])} for one in self.guests]

    def drop_guest(self) -> None:
        self.guests = []

    @property
    def weight(self) -> int:
        return 1 + len(self.guests)

    @property
    def seats(self) -> int:
        """The places this booking takes: the member, and each guest they bring."""
        return 1 + len(self.guests)

    def to_dict(self) -> dict:
        return {"member_id": self.member_id, "guest_name": self.guest_name, "guest_diet": self.guest_diet,
                "guest_allergies": list(self.guest_allergies), "bed": self.bed,
                "guests": [dict(one, allergies=list(one["allergies"])) for one in self.guests],
                "since": write_time(self.since) if self.since else None}

    @classmethod
    def from_dict(cls, data: dict) -> Booking:
        since = read_time(data["since"]) if data.get("since") else None
        if "guests" in data:
            return cls(int(data["member_id"]), bed=bool(data.get("bed", True)), since=since,
                       guests=[{"name": str(one["name"]), "diet": str(one.get("diet") or "none"),
                                "allergies": [str(a) for a in one.get("allergies", [])]} for one in data["guests"]])
        return cls(int(data["member_id"]), data.get("guest_name") or None, str(data.get("guest_diet") or "none"),
                   [str(a) for a in data.get("guest_allergies", [])], bool(data.get("bed", True)), since)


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
    places_kept: int = 0                 # places held back from everyone until an organiser uses them
    reserve_limit: int | None = None     # most bookings the waiting list may hold; None for no limit
    sheet_armed: str | None = None       # the sheet time this trip was seen waiting for
    sheet_sent: bool = False             # the trip sheet is sent, or was never to be
    leader_id: int | None = None         # the member leading the walk, who is going on it
    leader_extra: bool = False           # the leader takes none of the trip's places
    grade: str | None = None             # easy, moderate or hard
    distance_km: float | int | None = None   # up to 100, one figure after the point at most
    kit: list = field(default_factory=list)  # [{"name", "count"}] the club lends on this trip
    kit_taken: dict = field(default_factory=dict)   # member id -> {lowercase item name: how many they have}
    cars: list = field(default_factory=list)        # [{"id", "driver_id", "from", "leaves_at", "seats", "riders"}]
    noted: list = field(default_factory=list)       # members who have had the joining note
    missing_asked: dict = field(default_factory=dict)   # member id -> when they were last asked what is missing
    missing_sent: list = field(default_factory=list)    # members the timed mail has been settled for
    gifts: list = field(default_factory=list)       # places on offer, oldest first: {"giver", "to"} member ids
    gave_back: list = field(default_factory=list)   # who had kit, a lift or a duty freed when the trip was cancelled
    register: dict = field(default_factory=dict)    # member id -> {"present": bool, "guest": bool | None}
    deposit_pence: int | None = None                # what each person pays up front
    feedback: list = field(default_factory=list)    # {member_id, stars, comment, at}, oldest first
    days: int = 1                                   # how many days the trip lasts
    duties: list = field(default_factory=list)      # {name, people, done_by: [member ids in order]}
    needs_trips: int = 0                            # walks a member must have done before signing up
    needs_trips_grade: str | None = None            # ...of this grade or a harder one
    series: int | None = None                       # the first trip of the series this one was made in
    needs_at_least: int | None = None               # people (guests included) the trip needs to go ahead
    opens_on: str | None = None                     # the first day (YYYY-MM-DD) members may sign up
    watchers: list = field(default_factory=list)    # members to tell when sign-ups open
    budget_pence: int | None = None                 # what the trip should cost each person
    over_budget_sent: bool = False                  # the contacts have been told, and it is still over
    signups_closed: bool = False                    # closed by hand: nobody new comes on
    closed_reason: str | None = None
    timezone: str | None = None                     # the trip's own time zone: its date and clock are there
    decide_by: str | None = None                    # the day (YYYY-MM-DD) after which that is checked
    cancel_if_short: bool = False
    decided: bool = False                           # the check for decide_by has been made
    deposit_by: str | None = None                   # last day (YYYY-MM-DD) to pay the deposit
    deposit_told: list = field(default_factory=list)   # members written to about a short deposit
    deposits: dict = field(default_factory=dict)    # member id -> {"amount_pence", "held_by"}
    questions: list = field(default_factory=list)   # [{"id", "text", "choices", "required"}]
    next_question_id: int = 1
    answers_by: str | None = None                   # last day (YYYY-MM-DD) members may answer
    answers: dict = field(default_factory=dict)     # member id -> {question id: answer}
    messages: list = field(default_factory=list)    # [{"id", "at", "from_id", "to", "text"}], oldest first
    board: list = field(default_factory=list)       # [{"id", "at", "from_id", "text", "reply_to"}], oldest first
    board_tell: list = field(default_factory=list)  # members who asked for each new notice by mail
    next_notice_id: int = 1
    kit_back: dict = field(default_factory=dict)    # member id -> {item key: {"returned", "lost"}}
    kit_late_sent: bool = False
    thanked: bool = False                           # the leader has been thanked
    kept: dict = field(default_factory=dict)       # member id -> until when (UTC text) what they had is kept

    @staticmethod
    def kit_key(name: str) -> str:
        return name.strip().lower()

    def kit_taken_of(self, key: str, leaving_out_kept: bool = False) -> int:
        return sum(items.get(key, 0) for member_id, items in self.kit_taken.items()
                   if not (leaving_out_kept and member_id in self.kept))

    def kept_until(self, member_id: int) -> str | None:
        return self.kept.get(member_id)

    def kept_last(self, member_ids: list) -> list:
        """The same people, those whose things are only kept for them at the end."""
        return [m for m in member_ids if m not in self.kept] + [m for m in member_ids if m in self.kept]

    def kit_free(self, item: dict) -> int:
        return item["count"] - self.kit_taken_of(self.kit_key(item["name"]))

    def car(self, car_id: int) -> dict | None:
        return next((car for car in self.cars if car["id"] == car_id), None)

    def car_seat_of(self, member_id: int) -> dict | None:
        """The car this member has a seat in, if any."""
        return next((car for car in self.cars if any(r["member_id"] == member_id for r in car["riders"])), None)

    def car_free(self, car: dict) -> int:
        return car["seats"] - sum(rider["seats"] for rider in car["riders"])

    def release_kit(self, member_id: int) -> None:
        self.kit_taken.pop(member_id, None)
        self.kit_back.pop(member_id, None)

    def kit_returned(self, member_id: int, key: str) -> int:
        return self.kit_back.get(member_id, {}).get(key, {}).get("returned", 0)

    def kit_lost(self, member_id: int, key: str) -> int:
        return self.kit_back.get(member_id, {}).get(key, {}).get("lost", 0)

    def kit_out(self, member_id: int, key: str, now: datetime) -> int:
        """What somebody took and has neither brought back nor lost; nothing is out before the trip starts."""
        if not self.has_started(now):
            return 0
        taken = self.kit_taken.get(member_id, {}).get(key, 0)
        return max(0, taken - self.kit_returned(member_id, key) - self.kit_lost(member_id, key))

    def walk_text(self) -> str:
        """'hard, 14.5 km', 'easy' or '12 km'; empty when neither is set."""
        parts = []
        if self.grade:
            parts.append(self.grade)
        if self.distance_km is not None:
            parts.append(f"{self.distance_km} km")
        return ", ".join(parts)

    def has_started(self, now: datetime) -> bool:
        return now >= self.starts_at

    def is_open(self, now: datetime) -> bool:
        """Open for sign-ups and changes to who is going: not cancelled, not started."""
        return not self.cancelled and not self.has_started(now)

    def total(self) -> int:
        return sum(booking.weight for booking in self.going)

    def short_by(self) -> int | None:
        """How many more people are needed; None when the trip needs no number."""
        if self.needs_at_least is None:
            return None
        return max(0, self.needs_at_least - self.people_going())

    def capacity(self) -> int:
        """The places anybody may take: those not kept back."""
        return max(0, self.places - self.places_kept)

    def balance(self) -> int:
        return max(0, self.capacity() - self.places_taken())

    def lookup(self, member_id: int) -> Booking | None:
        for booking in self.going + self.waiting:
            if booking.member_id == member_id:
                return booking
        return None

    def is_listed(self, member_id: int) -> bool:
        return any(booking.member_id == member_id for booking in self.going)

    # ----- who has a place and who is waiting --------------------------------------------------

    def people_going(self) -> int:
        """Everybody going, the leader and all guests included."""
        return sum(booking.weight for booking in self.going)

    def places_taken(self) -> int:
        """Shown as `places_taken` on every trip and used to decide whether a sign-up fits: the people going,
        except a leader who is on top of the places."""
        exempt = self.leader_extra and self.leader_id is not None and self.is_going(self.leader_id)
        return self.people_going() - (1 if exempt else 0)

    def free_places(self) -> int:
        """What is left for the next sign-up, never below zero."""
        left = self.capacity() - self.places_taken()
        return left if left > 0 else 0

    def is_going(self, member_id: int) -> bool:
        return member_id in [booking.member_id for booking in self.going]

    def waiting_position(self, member_id: int) -> int | None:
        """Their number in the waiting list, counted from 1, or None when they are not on it."""
        people = [booking.member_id for booking in self.waiting]
        if member_id not in people:
            return None
        return people.index(member_id) + 1

    def is_full(self) -> bool:
        return self.free_places() == 0

    def strike(self, booking: Booking) -> None:
        if booking in self.going:
            self.going.remove(booking)
        else:
            self.waiting.remove(booking)

    def to_dict(self, keep_reminder_marks: bool = True) -> dict:
        return {
            "id": self.id, "title": self.title, "starts_at": write_time(self.starts_at),
            "places": self.places, "places_kept": self.places_kept, "created_by": self.created_by, "contacts": list(self.contacts),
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
            "sheet_armed": self.sheet_armed,
            "sheet_sent": self.sheet_sent,
            "leader_id": self.leader_id, "leader_extra": self.leader_extra,
            "grade": self.grade,
            "distance_km": self.distance_km,
            "kit": [dict(item) for item in self.kit],
            "kit_taken": {str(member_id): dict(items) for member_id, items in self.kit_taken.items() if items},
            "kit_back": {str(m): {key: dict(one) for key, one in items.items()} for m, items in self.kit_back.items()},
            "kit_late_sent": self.kit_late_sent, "thanked": self.thanked,
            "kept": {str(m): until for m, until in self.kept.items()},
            "messages": [dict(item) for item in self.messages],
            "board": [dict(item) for item in self.board], "board_tell": list(self.board_tell),
            "next_notice_id": self.next_notice_id,
            "questions": [dict(q) for q in self.questions],
            "deposit_pence": self.deposit_pence,
            "noted": list(self.noted), "gave_back": list(self.gave_back),
            "gifts": [dict(one) for one in self.gifts],
            "missing_asked": {str(m): t for m, t in self.missing_asked.items()},
            "missing_sent": list(self.missing_sent),
            "register": {str(m): dict(one) for m, one in self.register.items()},
            "deposit_by": self.deposit_by,
            "feedback": [dict(one) for one in self.feedback], "days": self.days, "duties": [{"name": d["name"], "people": d["people"], "done_by": list(d["done_by"])}
                                      for d in self.duties], "needs_trips": self.needs_trips, "needs_trips_grade": self.needs_trips_grade, "series": self.series, "needs_at_least": self.needs_at_least, "decide_by": self.decide_by,
            "opens_on": self.opens_on, "watchers": list(self.watchers),
            "budget_pence": self.budget_pence, "over_budget_sent": self.over_budget_sent,
            "signups_closed": self.signups_closed, "closed_reason": self.closed_reason,
            "timezone": self.timezone,
            "cancel_if_short": self.cancel_if_short, "decided": self.decided,
            "deposit_told": list(self.deposit_told),
            "deposits": {str(m): dict(d) for m, d in self.deposits.items()},
            "next_question_id": self.next_question_id,
            "answers_by": self.answers_by,
            "answers": {str(m): {str(q): a for q, a in have.items()} for m, have in self.answers.items() if have},
            "cars": [{**car, "riders": [dict(rider) for rider in car["riders"]]} for car in self.cars],
        }

    @classmethod
    def from_dict(cls, data: dict) -> Trip:
        return cls(
            id=int(data["id"]), title=str(data["title"]), starts_at=read_time(data["starts_at"]),
            places=int(data["places"]), places_kept=int(data.get("places_kept") or 0), created_by=int(data.get("created_by", 0)),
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
            reserve_limit=data.get("reserve_limit"),
            sheet_armed=data.get("sheet_armed"),
            sheet_sent=bool(data.get("sheet_sent", False)),
            leader_id=data.get("leader_id"),
            leader_extra=bool(data.get("leader_extra", False)),
            grade=data.get("grade"),
            distance_km=data.get("distance_km"),
            kit=[{"name": str(item["name"]), "count": int(item["count"])} for item in data.get("kit") or []],
            kit_taken={int(member_id): {str(key): int(n) for key, n in items.items()}
                       for member_id, items in (data.get("kit_taken") or {}).items()},
            kit_back={int(m): {str(key): {"returned": int(one.get("returned", 0)), "lost": int(one.get("lost", 0))}
                               for key, one in items.items()}
                      for m, items in (data.get("kit_back") or {}).items()},
            kit_late_sent=bool(data.get("kit_late_sent", False)), thanked=bool(data.get("thanked", False)),
            kept={int(m): str(until) for m, until in (data.get("kept") or {}).items()},
            cars=[{"id": int(car["id"]), "driver_id": int(car["driver_id"]), "from": str(car["from"]),
                   "leaves_at": str(car["leaves_at"]), "seats": int(car["seats"]),
                   "fuel_cost_id": None if car.get("fuel_cost_id") is None else int(car["fuel_cost_id"]),
                   "riders": [{"member_id": int(r["member_id"]), "seats": int(r["seats"])}
                              for r in car.get("riders") or []]} for car in data.get("cars") or []],
            questions=[{"id": int(q["id"]), "text": str(q["text"]),
                        "choices": [str(c) for c in q["choices"]] if q.get("choices") else None,
                        "required": bool(q.get("required", False))} for q in data.get("questions") or []],
            deposit_pence=data.get("deposit_pence"),
            noted=[int(m) for m in data.get("noted") or []],
            missing_asked={int(m): str(t) for m, t in (data.get("missing_asked") or {}).items()},
            missing_sent=[int(m) for m in data.get("missing_sent") or []],
            gave_back=[int(m) for m in data.get("gave_back") or []],
            gifts=[{"giver": int(one["giver"]), "to": int(one["to"])} for one in data.get("gifts") or []],
            register={int(m): {"present": bool(one["present"]), "guest": one.get("guest"),
                                 **({"guests_absent": list(one["guests_absent"])} if one.get("guests_absent") else {})}
                      for m, one in (data.get("register") or {}).items()},
            deposit_by=data.get("deposit_by"),
            feedback=[{"member_id": int(one["member_id"]), "stars": int(one["stars"]),
                       "comment": str(one.get("comment") or ""), "at": str(one["at"])}
                      for one in data.get("feedback") or []],
            days=int(data.get("days") or 1),
            duties=[{"name": d["name"], "people": int(d["people"]), "done_by": [int(m) for m in d.get("done_by", [])]}
                    for d in data.get("duties") or []],
            needs_trips=int(data.get("needs_trips") or 0), needs_trips_grade=data.get("needs_trips_grade"),
            series=None if data.get("series") is None else int(data["series"]),
            needs_at_least=data.get("needs_at_least"), decide_by=data.get("decide_by"),
            opens_on=data.get("opens_on"), watchers=[int(m) for m in data.get("watchers") or []],
            budget_pence=data.get("budget_pence"), over_budget_sent=bool(data.get("over_budget_sent", False)),
            signups_closed=bool(data.get("signups_closed", False)), closed_reason=data.get("closed_reason") or None,
            timezone=data.get("timezone") or None,
            cancel_if_short=bool(data.get("cancel_if_short", False)), decided=bool(data.get("decided", False)),
            deposit_told=[int(m) for m in data.get("deposit_told") or []],
            deposits={int(m): {"amount_pence": int(d["amount_pence"]), "held_by": int(d["held_by"])}
                      for m, d in (data.get("deposits") or {}).items()},
            next_question_id=int(data.get("next_question_id") or 1),
            answers_by=data.get("answers_by"),
            answers={int(m): {int(q): str(a) for q, a in have.items()}
                     for m, have in (data.get("answers") or {}).items()},
            messages=[{"id": int(item["id"]), "at": str(item["at"]), "from_id": item.get("from_id"),
                       "to": str(item["to"]), "text": str(item["text"])} for item in data.get("messages") or []],
            board=[{"id": int(item["id"]), "at": str(item["at"]),
                    "from_id": None if item.get("from_id") is None else int(item["from_id"]),
                    "text": None if item.get("text") is None else str(item["text"]),
                    "reply_to": None if item.get("reply_to") is None else int(item["reply_to"])}
                   for item in data.get("board") or []],
            board_tell=[int(m) for m in data.get("board_tell") or []],
            next_notice_id=int(data.get("next_notice_id") or 1),
        )


@dataclass
class ClubRecord:
    """Everything the club owns. `to_dict` is the one list of what is kept: the saved file, the
    export and the check for unsaved changes are all made from it."""

    members: dict[int, Member] = field(default_factory=dict)
    trips: dict[int, Trip] = field(default_factory=dict)
    log: list[dict] = field(default_factory=list)
    mail_failures: list[dict] = field(default_factory=list)
    old_waiting_positions: dict[str, int] = field(default_factory=dict)  # where people stood before they left
    meal_plans: dict[int, TripMeals] = field(default_factory=dict)   # trip id -> its meals
    diets: dict[int, Diet] = field(default_factory=dict)             # member id -> dietary needs
    ledgers: dict[int, Ledger] = field(default_factory=dict)  # B: shared costs, by trip
    mailbox: list[dict] = field(default_factory=list)  # the mail each member has had, as it was written
    mail_next: int = 1
    polls: list[dict] = field(default_factory=list)   # which-day polls, with their answers
    poll_next: int = 1
    deleted_trips: list[dict] = field(default_factory=list)  # {"id","title","starts_at","deleted_at","deleted_by"}

    def next_member_id(self) -> int:
        return max(self.members, default=0) + 1

    def next_trip_id(self) -> int:
        return max([*self.trips, *(one["id"] for one in self.deleted_trips)], default=0) + 1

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
            "deleted_trips": [dict(one) for one in self.deleted_trips],
            "mailbox": [dict(one) for one in self.mailbox],
            "mail_next": self.mail_next,
            "polls": json.loads(json.dumps(self.polls)),
            "poll_next": self.poll_next,
        }

    @classmethod
    def from_dict(cls, data: dict) -> ClubRecord:
        members = [Member.from_dict(item) for item in data.get("members", [])]
        trips = [Trip.from_dict(item) for item in data.get("trips", [])]
        return cls(
            members={member.id: member for member in members},
            trips={trip.id: trip for trip in trips},
            log=[{"own": False, "refused": None, **entry} for entry in data.get("log", [])],
            mail_failures=list(data.get("mail_failures", [])),
            old_waiting_positions=dict(data.get("old_waiting_positions", {})),
            meal_plans={int(k): TripMeals.from_dict(v) for k, v in data.get("meal_plans", {}).items()},
            diets={int(k): Diet.from_dict(v) for k, v in data.get("diets", {}).items()},
            ledgers={int(trip_id): Ledger.from_dict(item) for trip_id, item in data.get("ledgers", {}).items()},
            mailbox=[dict(one) for one in data.get("mailbox", [])],
            mail_next=int(data.get("mail_next", 1)),
            polls=json.loads(json.dumps(data.get("polls", []))),
            poll_next=int(data.get("poll_next", 1)),
            deleted_trips=[{"id": int(one["id"]), "title": str(one["title"]), "starts_at": str(one["starts_at"]),
                            "deleted_at": str(one["deleted_at"]), "deleted_by": str(one["deleted_by"])}
                           for one in data.get("deleted_trips", [])],
        )
