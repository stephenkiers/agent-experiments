"""Polls: which day suits you? Members answer yes, maybe or no to each time offered; an organiser then
makes a trip of one of them and everybody who said yes is signed up, in the order they said it.

A poll's answers are kept per option: `votes` (member -> answer) and `yes_order`, the members who now
say yes, oldest yes first. Answering yes again changes nothing; another answer and back to yes goes last.
Who has left the club counts nowhere, and nothing here sends mail.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import TYPE_CHECKING

from .clock import member_zone, read_time, write_time
from .refusals import Refusal, bad_request, not_found

if TYPE_CHECKING:
    from .office import Caller, ClubOffice
    from .records import ClubRecord, Member

ANSWERS = ("yes", "maybe", "no")
FEWEST_OPTIONS, MOST_OPTIONS = 2, 10


@dataclass
class PollOption:
    starts_at: datetime
    votes: dict[int, str] = field(default_factory=dict)
    yes_order: list[int] = field(default_factory=list)

    def answer(self, member_id: int, answer: str | None) -> None:
        if answer is None:
            self.votes.pop(member_id, None)
        else:
            self.votes[member_id] = answer
        if answer == "yes":
            if member_id not in self.yes_order:
                self.yes_order.append(member_id)
        elif member_id in self.yes_order:
            self.yes_order.remove(member_id)

    def to_dict(self) -> dict:
        return {"starts_at": write_time(self.starts_at),
                "votes": {str(member_id): answer for member_id, answer in self.votes.items()},
                "yes_order": list(self.yes_order)}

    @classmethod
    def from_dict(cls, data: dict) -> "PollOption":
        votes = {int(k): str(v) for k, v in (data.get("votes") or {}).items()}
        order = [int(m) for m in data.get("yes_order") or [] if votes.get(int(m)) == "yes"]
        return cls(read_time(data["starts_at"]), votes, order)


@dataclass
class Poll:
    id: int
    title: str
    closes_on: str
    options: list[PollOption]
    made_trip: bool = False  # once a trip was made, the poll stays closed even if the trip is deleted
    trip_id: int | None = None

    def to_dict(self) -> dict:
        return {"id": self.id, "title": self.title, "closes_on": self.closes_on,
                "options": [option.to_dict() for option in self.options],
                "made_trip": self.made_trip, "trip_id": self.trip_id}

    @classmethod
    def from_dict(cls, data: dict) -> "Poll":
        trip_id = data.get("trip_id")
        return cls(int(data["id"]), str(data["title"]), str(data["closes_on"]),
                   [PollOption.from_dict(item) for item in data.get("options") or []],
                   bool(data.get("made_trip", trip_id is not None)), None if trip_id is None else int(trip_id))


def merge_polls(record: "ClubRecord", d: int, s: int) -> None:
    """The double's answers become the one who stays'; where both answered, the one who stays' counts."""
    for poll in record.polls.values():
        for option in poll.options:
            if d not in option.votes:
                continue
            if s in option.votes:
                option.votes.pop(d)
                if d in option.yes_order:
                    option.yes_order.remove(d)
            else:
                option.votes[s] = option.votes.pop(d)
                if d in option.yes_order:
                    option.yes_order[option.yes_order.index(d)] = s


def _active(record: "ClubRecord", member_id: int) -> "Member | None":
    member = record.member(member_id)
    return member if member is not None and member.active else None


class PollDesk:
    def __init__(self, office: "ClubOffice"):
        self.office = office

    def _poll(self, poll_id: int) -> Poll:
        poll = self.office.record.polls.get(poll_id)
        if poll is None:
            raise not_found("poll")
        return poll

    def _closed(self, poll: Poll, member: "Member", places) -> bool:
        if poll.made_trip:
            return True
        today = places.now.astimezone(member_zone(member.timezone, self.office.settings.zone)).date()
        return today > date.fromisoformat(poll.closes_on)

    # ----- making and removing -------------------------------------------------------------------

    def create(self, caller: "Caller", body: dict) -> dict:
        office = self.office
        with office._work() as places:
            office._organiser(places, caller)
            title = body.get("title")
            if not isinstance(title, str) or not title.strip():
                raise bad_request("Please give the poll a title.", "title_required")
            options = body.get("options")
            if not isinstance(options, list) or not FEWEST_OPTIONS <= len(options) <= MOST_OPTIONS:
                raise bad_request(f"Please give {FEWEST_OPTIONS} to {MOST_OPTIONS} times as `options`.", "options_bad")
            times = []
            for item in options:
                try:
                    if not isinstance(item, str):
                        raise ValueError
                    times.append(read_time(item))
                except ValueError:
                    raise bad_request("Each option must be a date and time such as 2027-05-01T08:00:00Z.",
                                      "options_bad")
            if len(set(times)) != len(times):
                raise bad_request("The options must be different times.", "options_bad")
            if any(moment <= places.now for moment in times):
                raise bad_request("Each option must be a time in the future.", "options_past")
            closes_on = body.get("closes_on")
            try:
                if not isinstance(closes_on, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", closes_on):
                    raise ValueError
                date.fromisoformat(closes_on)
            except ValueError:
                raise bad_request("The last day for answering must be a day written like 2027-05-01.",
                                  "closes_on_bad")
            record = office.record
            poll_id = record.next_poll_id()
            record.polls[poll_id] = Poll(poll_id, title.strip(), closes_on, [PollOption(t) for t in times])
            return {"id": poll_id}

    def delete(self, caller: "Caller", poll_id: int) -> dict:
        with self.office._work() as places:
            self.office._organiser(places, caller)
            poll = self._poll(poll_id)
            del self.office.record.polls[poll.id]
            self.office.record.poll_gone = max(self.office.record.poll_gone, poll.id)
            return {}

    # ----- answering -----------------------------------------------------------------------------

    def vote(self, caller: "Caller", poll_id: int, body: dict) -> dict:
        with self.office._work() as places:
            member = self.office._who(places, caller)
            poll = self._poll(poll_id)
            votes = body.get("votes")
            if not isinstance(votes, dict):
                raise bad_request("Please give `votes` as an object of option numbers and answers.", "votes_bad")
            changes = []
            for key, answer in votes.items():
                if not re.fullmatch(r"[1-9][0-9]{0,3}", key) or int(key) > len(poll.options):
                    raise bad_request(f"There is no option {key} in this poll.", "option_bad")
                if answer is not None and (not isinstance(answer, str) or answer not in ANSWERS):
                    raise bad_request("An answer must be yes, maybe, no, or null for none.", "answer_bad")
                changes.append((poll.options[int(key) - 1], answer))
            if self._closed(poll, member, places):
                raise Refusal(409, "This poll is closed, so it can no longer be answered.", "poll_closed")
            for option, answer in changes:
                option.answer(member.id, answer)
            return {}

    # ----- reading -------------------------------------------------------------------------------

    def show(self, caller: "Caller") -> dict:
        office = self.office
        with office._work() as places:
            viewer = office._who(places, caller)
            record = office.record
            out = []
            for poll in sorted(record.polls.values(), key=lambda p: -p.id):
                options = []
                for number, option in enumerate(poll.options, start=1):
                    counts = {answer: 0 for answer in ANSWERS}
                    for member_id, answer in option.votes.items():
                        if _active(record, member_id) is not None:
                            counts[answer] += 1
                    item = {"id": number, "starts_at": write_time(option.starts_at), **counts,
                            "mine": option.votes.get(viewer.id)}
                    if viewer.organiser:
                        item["yes_from"] = [{"member_id": m, "name": _active(record, m).name_seen_by(viewer)}
                                            for m in option.yes_order if _active(record, m) is not None]
                    options.append(item)
                out.append({"id": poll.id, "title": poll.title, "closes_on": poll.closes_on,
                            "closed": self._closed(poll, viewer, places),
                            "trip_id": poll.trip_id if poll.trip_id in record.trips else None,
                            "options": options})
            return {"polls": out}

    # ----- making a trip of it -------------------------------------------------------------------

    def make_trip(self, caller: "Caller", poll_id: int, body: dict) -> dict:
        office = self.office
        with office._work() as places:
            organiser = office._organiser(places, caller)
            poll = self._poll(poll_id)
            for key in ("starts_at", "repeat"):
                if key in body:
                    raise bad_request(f"A trip made from a poll takes its start from the option, so leave out {key}.",
                                      f"{key}_not_allowed")
            number = body.get("option")
            if isinstance(number, bool) or not isinstance(number, int) or not 1 <= number <= len(poll.options):
                raise bad_request("Please give the number of one of the poll's options as `option`.", "option_bad")
            option = poll.options[number - 1]
            if option.starts_at <= places.now:
                raise bad_request("That option's time has passed.", "option_past")
            trip_body = {key: value for key, value in body.items() if key != "option"}
            trip_body["starts_at"] = write_time(option.starts_at)
            if trip_body.get("title") is None:
                trip_body["title"] = poll.title
            if poll.made_trip:
                raise Refusal(409, "A trip has been made from this poll already.", "poll_has_trip")
            first = office._create_trips(places, organiser, trip_body)
            trip = office.record.trips[first["id"]]
            poll.made_trip, poll.trip_id = True, trip.id
            entries = []
            for member_id in option.yes_order:
                member = _active(office.record, member_id)
                if member is not None:
                    entries.append((member, office._signup_values({})))
            outcomes = office._deal_with(places, trip, organiser, entries)
            booked, left_out = [], []
            for (member, _), (status, message) in zip(entries, outcomes):
                if status == "refused":
                    left_out.append({"member_id": member.id, "message": message})
                    continue
                booked.append(member.id)
                office._log(places, organiser, "signed up a member", member=member, trip=trip, newer=True)
            return {"id": trip.id, "booked": booked, "left_out": left_out}


def poll_routes(office: "ClubOffice") -> list[tuple[str, str, object]]:
    desk = PollDesk(office)
    return [
        ("POST", r"/polls", lambda caller, body, query: (201, desk.create(caller, body))),
        ("GET", r"/polls", lambda caller, body, query: desk.show(caller)),
        ("PUT", r"/polls/(\d+)/votes", lambda caller, body, query, poll_id: desk.vote(caller, poll_id, body)),
        ("POST", r"/polls/(\d+)/trip",
         lambda caller, body, query, poll_id: (201, desk.make_trip(caller, poll_id, body))),
        ("DELETE", r"/polls/(\d+)", lambda caller, body, query, poll_id: desk.delete(caller, poll_id)),
    ]
