"""Which day suits you? A poll of times; members answer yes, maybe or no; a trip is made of one of them."""

from __future__ import annotations

from .clock import read_time, write_time
from .meal_input import day
from .refusals import Refusal, bad_request, not_found

ANSWERS = ("yes", "maybe", "no")


def routes(office):
    return [
        ("POST", r"/polls", lambda caller, body, query: (201, create(office, caller, body))),
        ("GET", r"/polls", lambda caller, body, query: show(office, caller)),
        ("PUT", r"/polls/(\d+)/votes", lambda caller, body, query, poll_id: vote(office, caller, int(poll_id), body)),
        ("POST", r"/polls/(\d+)/trip", lambda caller, body, query, poll_id: (201, make_trip(office, caller, int(poll_id), body))),
        ("DELETE", r"/polls/(\d+)", lambda caller, body, query, poll_id: remove(office, caller, int(poll_id))),
    ]


def _poll(office, poll_id: int) -> dict:
    found = next((one for one in office.record.polls if one["id"] == poll_id), None)
    if found is None:
        raise not_found("poll")
    return found


def _today(office, book) -> str:
    return book.now.astimezone(office.settings.zone).date().isoformat()


def _closed(office, book, poll: dict) -> bool:
    return poll["trip_id"] is not None or _today(office, book) > poll["closes_on"]


def create(office, caller, body: dict) -> dict:
    with office._work() as book:
        who = office._organiser(book, caller)
        body = body if isinstance(body, dict) else {}
        title = body.get("title")
        if not isinstance(title, str) or not title.strip() or len(title.strip()) > 200:
            raise bad_request("Please give the poll a title of up to 200 characters.", "title_bad")
        options = body.get("options")
        if not isinstance(options, list) or not 2 <= len(options) <= 10:
            raise bad_request("A poll needs 2 to 10 options.", "options_bad")
        times = []
        for item in options:
            try:
                if not isinstance(item, str):
                    raise ValueError
                moment = read_time(item)
            except ValueError:
                raise bad_request("Each option must be a date and time such as 2027-05-01T08:00:00Z.",
                                  "options_bad") from None
            if moment <= book.now:
                raise bad_request("Every option must be in the future.", "options_past")
            if moment in times:
                raise bad_request("The options must be different times.", "options_same")
            times.append(moment)
        closes_on = body.get("closes_on")
        if closes_on is None:
            raise bad_request("Please give the last day for answering.", "closes_on_required")
        closes_on = day(closes_on, "last day for answering")
        if closes_on < _today(office, book):
            raise bad_request("The last day for answering cannot be in the past.", "closes_on_past")
        record = office.record
        number = max(record.poll_next, max((one["id"] for one in record.polls), default=0) + 1)
        record.poll_next = number + 1
        record.polls.append({"id": number, "title": title.strip(), "closes_on": closes_on, "trip_id": None,
                             "options": [{"id": at, "starts_at": write_time(moment), "yes": [], "maybe": [], "no": []}
                                         for at, moment in enumerate(times, 1)]})
        office._log(book, who, "created a poll")
        return {"id": number}


def _counted(office, ids: list[int]) -> list[int]:
    """Whoever has left the club counts in no poll."""
    out = []
    for member_id in ids:
        member = office.record.member(member_id)
        if member is not None and member.active and not member.forgotten:
            out.append(member_id)
    return out


def show(office, caller) -> dict:
    with office._work() as book:
        viewer = office._who(book, caller)
        polls = []
        for poll in sorted(office.record.polls, key=lambda one: one["id"], reverse=True):
            options = []
            for option in poll["options"]:
                lists = {answer: _counted(office, option[answer]) for answer in ANSWERS}
                mine = next((answer for answer in ANSWERS if viewer.id in lists[answer]), None)
                shown = {"id": option["id"], "starts_at": option["starts_at"], "yes": len(lists["yes"]),
                         "maybe": len(lists["maybe"]), "no": len(lists["no"]), "mine": mine}
                if viewer.organiser:
                    shown["yes_from"] = [{"member_id": one, "name": office.record.member(one).name}
                                         for one in lists["yes"]]
                options.append(shown)
            trip_id = poll["trip_id"] if poll["trip_id"] in office.record.trips else None
            polls.append({"id": poll["id"], "title": poll["title"], "closes_on": poll["closes_on"],
                          "closed": _closed(office, book, poll), "trip_id": trip_id, "options": options})
        return {"polls": polls}


def vote(office, caller, poll_id: int, body: dict) -> dict:
    with office._work() as book:
        who = office._who(book, caller)
        poll = _poll(office, poll_id)
        votes = body.get("votes") if isinstance(body, dict) else None
        if not isinstance(votes, dict):
            raise bad_request("Please give your answers as votes: {option number: answer}.", "votes_bad")
        known = {str(option["id"]): option for option in poll["options"]}
        for key, answer in votes.items():
            if key not in known:
                raise bad_request("This poll has no option " + str(key) + ".", "option_unknown")
            if answer is not None and answer not in ANSWERS:
                raise bad_request("An answer is yes, maybe, no or null.", "answer_bad")
        office._intend(book, who, "answered a poll")
        if _closed(office, book, poll):
            raise Refusal(409, "This poll is closed, so it can no longer be answered.", "poll_closed")
        changed = False
        for key, answer in votes.items():
            option = known[key]
            now = next((one for one in ANSWERS if who.id in option[one]), None)
            if now == answer:
                continue
            for one in ANSWERS:
                if who.id in option[one]:
                    option[one].remove(who.id)
            if answer is not None:
                option[answer].append(who.id)
            changed = True
        if changed:
            office._did(book, who, "answered a poll")
        return {}


def make_trip(office, caller, poll_id: int, body: dict) -> dict:
    with office._work() as book:
        who = office._organiser(book, caller)
        poll = _poll(office, poll_id)
        body = dict(body) if isinstance(body, dict) else {}
        for key in ("starts_at", "repeat"):
            if key in body:
                raise bad_request(f"A trip made of a poll takes its time from the poll, so {key} cannot be given.",
                                  f"{key}_not_allowed")
        number = body.pop("option", None)
        chosen = None
        if not isinstance(number, bool) and isinstance(number, int):
            chosen = next((one for one in poll["options"] if one["id"] == number), None)
        if chosen is None:
            raise bad_request("This poll has no such option.", "option_unknown")
        if read_time(chosen["starts_at"]) <= book.now:
            raise bad_request("That option's time has already passed.", "option_past")
        body["starts_at"] = chosen["starts_at"]
        body.setdefault("title", poll["title"])
        trip = office._build_trip(book, who, body, 0, None)
        office._intend(book, who, "made a trip of a poll")
        if poll["trip_id"] is not None:
            raise Refusal(409, "A trip has been made of this poll already.", "poll_has_trip")
        office.record.trips[trip.id] = trip
        poll["trip_id"] = trip.id
        office._log(book, who, "created a trip", trip=trip)
        booked, left_out = [], []
        for member_id in _counted(office, chosen["yes"]):
            member = office.record.member(member_id)
            first = len(book.rows)
            try:
                book.update_entry(trip, member, None, True, None, None)
            except Refusal as problem:
                del book.rows[first:]
                left_out.append({"member_id": member_id, "message": problem.message})
                continue
            if member_id == who.id:   # the caller is signed up, but not mailed
                book.rows[first:] = [row for row in book.rows[first:] if row.member_id != who.id]
            if trip.lookup(member_id) is None:
                continue
            booked.append(member_id)
            office._log(book, who, "signed up a member", member=member, trip=trip)
        return {"id": trip.id, "booked": booked, "left_out": left_out}


def remove(office, caller, poll_id: int) -> dict:
    with office._work() as book:
        who = office._organiser(book, caller)
        poll = _poll(office, poll_id)
        office.record.polls.remove(poll)
        office._log(book, who, "took a poll away")
        return {}


def merge_polls(record, double_id: int, keeper_id: int) -> None:
    """One person twice: the one who stays answers first; otherwise the double's answer becomes theirs."""
    for poll in record.polls:
        for option in poll["options"]:
            answered = any(keeper_id in option[one] for one in ANSWERS)
            for one in ANSWERS:
                ids = option[one]
                if double_id not in ids:
                    continue
                if answered:
                    ids.remove(double_id)
                else:
                    ids[ids.index(double_id)] = keeper_id
                    answered = True
