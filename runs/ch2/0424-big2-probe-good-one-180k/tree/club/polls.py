"""Polls: which day suits you? Members answer yes, maybe or no to each time; an organiser makes the trip."""

from __future__ import annotations

from . import checks
from .clock import local_date, read_time, write_time
from .office import Caller, ClubOffice
from .records import Member
from .refusals import Refusal, bad_request, not_found
from .poll_book import counts, yes_from

ANSWERS = ("yes", "maybe", "no")


class PollDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def _poll(self, poll_id: int) -> dict:
        poll = self.office.record.polls.get(poll_id)
        if poll is None:
            raise not_found("poll")
        return poll

    def _closed(self, places, poll: dict, who: Member) -> bool:
        if poll["trip_made"]:
            return True
        return local_date(places.now, who, self.office.settings.zone).isoformat() > poll["closes_on"]

    # ----- making and removing -------------------------------------------------------------------

    def make(self, caller: Caller, body: dict) -> dict:
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            title = checks.text(body, "title", "poll title")
            if not title:
                raise bad_request("Please give the poll a title.", "title_required")
            options = body.get("options")
            if not isinstance(options, list) or not 2 <= len(options) <= 10:
                raise bad_request("Please give 2 to 10 options.", "options_bad")
            moments = []
            for value in options:
                if not isinstance(value, str):
                    raise bad_request("Each option must be a date and time such as 2027-05-01T08:00:00Z.",
                                      "options_bad")
                try:
                    moment = read_time(value)
                except ValueError:
                    raise bad_request("Each option must be a date and time such as 2027-05-01T08:00:00Z.",
                                      "options_bad")
                if moment <= places.now:
                    raise bad_request("Each option must be in the future.", "options_past")
                moments.append(moment)
            if len({m for m in moments}) != len(moments):
                raise bad_request("The options must be different times.", "options_same")
            closes_on = checks.calendar_date(body.get("closes_on"), "closes_on")
            record = self.office.record
            record.poll_serial += 1
            number = record.poll_serial
            record.polls[number] = {
                "id": number, "title": title, "closes_on": closes_on, "created_by": organiser.id,
                "options": [{"id": i, "starts_at": write_time(m)} for i, m in enumerate(moments, 1)],
                "answers": {}, "yes_order": {}, "trip_made": False, "trip_id": None}
            self.office._log_call(places, organiser, "made a poll")
            return {"id": number}

    def delete(self, caller: Caller, poll_id: int) -> dict:
        with self.office._work() as places:
            organiser = self.office._organiser(places, caller)
            self._poll(poll_id)
            del self.office.record.polls[poll_id]
            self.office._log_call(places, organiser, "took a poll away")
            return {}

    # ----- answering and reading -----------------------------------------------------------------

    def vote(self, caller: Caller, poll_id: int, body: dict) -> dict:
        with self.office._work() as places:
            me = self.office._who(places, caller)
            poll = self._poll(poll_id)
            votes = body.get("votes") if isinstance(body, dict) else None
            if not isinstance(votes, dict):
                raise bad_request("Please give votes as an object of option numbers and answers.", "votes_bad")
            known = {str(o["id"]) for o in poll["options"]}
            for option_id, answer in votes.items():
                if option_id not in known:
                    raise bad_request(f"The poll has no option {option_id}.", "option_bad")
                if answer is not None and (not isinstance(answer, str) or answer not in ANSWERS):
                    raise bad_request("An answer is yes, maybe, no or null.", "answer_bad")
            self.office._intend(places, me, "answered a poll")
            if self._closed(places, poll, me):
                raise Refusal(409, "That poll is closed, so it takes no more answers.", "poll_closed")
            mine = poll["answers"].setdefault(str(me.id), {})
            changed = False
            for option_id, answer in votes.items():
                if mine.get(option_id) == answer:
                    continue
                changed = True
                order = poll["yes_order"].setdefault(option_id, [])
                if mine.get(option_id) == "yes" and me.id in order:
                    order.remove(me.id)
                if answer is None:
                    mine.pop(option_id, None)
                else:
                    mine[option_id] = answer
                    if answer == "yes":
                        order.append(me.id)
            if changed:
                self.office._log_call(places, me, "answered a poll", member=me)
            return {}

    def show(self, caller: Caller) -> dict:
        with self.office._work() as places:
            me = self.office._who(places, caller)
            record = self.office.record
            polls = []
            for poll in sorted(record.polls.values(), key=lambda p: p["id"], reverse=True):
                options = []
                for option in poll["options"]:
                    entry = {"id": option["id"], "starts_at": option["starts_at"],
                             **counts(record, poll, option),
                             "mine": poll["answers"].get(str(me.id), {}).get(str(option["id"]))}
                    if me.organiser:
                        entry["yes_from"] = [{"member_id": m.id, "name": m.name}
                                             for m in yes_from(record, poll, option)]
                    options.append(entry)
                trip_id = poll["trip_id"] if poll["trip_id"] in record.trips else None
                polls.append({"id": poll["id"], "title": poll["title"], "closes_on": poll["closes_on"],
                              "closed": self._closed(places, poll, me), "trip_id": trip_id, "options": options})
            return {"polls": polls}

    # ----- the trip ------------------------------------------------------------------------------

    def make_trip(self, caller: Caller, poll_id: int, body: dict) -> dict:
        office = self.office
        with office._work() as places:
            organiser = office._organiser(places, caller)
            poll = self._poll(poll_id)
            for key in ("starts_at", "repeat"):
                if key in body:
                    raise bad_request(f"A trip made from a poll takes its time from the option, so leave out {key}.",
                                      f"{key}_not_allowed")
            wanted = body.get("option")
            option = None
            if isinstance(wanted, int) and not isinstance(wanted, bool):
                option = next((o for o in poll["options"] if o["id"] == wanted), None)
            if option is None:
                raise bad_request("The poll has no such option.", "option_bad")
            if read_time(option["starts_at"]) <= places.now:
                raise bad_request("That option's time has passed.", "option_past")
            trip_body = {k: v for k, v in body.items() if k != "option"}
            trip_body["starts_at"] = option["starts_at"]
            if trip_body.get("title") is None:
                trip_body["title"] = poll["title"]
            first_id, made = office._build_trips(trip_body, organiser)
            office._intend(places, organiser, "made a trip from a poll")
            if poll["trip_made"]:
                raise Refusal(409, "A trip has already been made from that poll.", "poll_has_trip")
            trip = made[0]
            office._add_trips(places, organiser, made)
            poll["trip_made"], poll["trip_id"] = True, trip.id
            booked, left_out = [], []
            for member in yes_from(office.record, poll, option):
                mark = len(places.notices)
                try:
                    places.sign_up(trip, member, None, True, by_organiser=True)
                except Refusal as refusal:
                    left_out.append({"member_id": member.id, "message": refusal.message})
                    continue
                if member.id == organiser.id:
                    places.notices[mark:] = [n for n in places.notices[mark:] if n.member_id != organiser.id]
                booked.append(member.id)
                office._log_call(places, organiser, "signed up a member", member=member, trip=trip)
            return {"id": trip.id, "booked": booked, "left_out": left_out}


def poll_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    desk = PollDesk(office)
    return [
        ("POST", r"/polls", lambda caller, body, query: (201, desk.make(caller, body))),
        ("GET", r"/polls", lambda caller, body, query: desk.show(caller)),
        ("PUT", r"/polls/(\d+)/votes", lambda caller, body, query, poll_id: desk.vote(caller, int(poll_id), body)),
        ("POST", r"/polls/(\d+)/trip",
         lambda caller, body, query, poll_id: (201, desk.make_trip(caller, int(poll_id), body))),
        ("DELETE", r"/polls/(\d+)", lambda caller, body, query, poll_id: desk.delete(caller, int(poll_id))),
    ]
