"""A notice board for each trip, for the people booked on it and the organisers."""

from __future__ import annotations

from . import audit
from .audit import Entry
from .clock import write_time
from .refusals import Refusal, bad_request, not_found


def routes(office):
    return [
        ("POST", r"/trips/(\d+)/board",
         lambda caller, body, query, trip_id: (201, post(office, caller, int(trip_id), body))),
        ("GET", r"/trips/(\d+)/board", lambda caller, body, query, trip_id: show(office, caller, int(trip_id))),
        ("PUT", r"/trips/(\d+)/board/tell",
         lambda caller, body, query, trip_id: tell(office, caller, int(trip_id), body)),
        ("DELETE", r"/trips/(\d+)/board/(\d+)",
         lambda caller, body, query, trip_id, notice_id: take_down(office, caller, int(trip_id), int(notice_id))),
    ]


def _allowed(who, trip) -> Refusal | None:
    if who.organiser or trip.lookup(who.id) is not None:
        return None
    return Refusal(403, "Only people booked on this trip and organisers can use its notice board.", "not_booked")


def _notice(trip, notice_id):
    return next((one for one in trip.board if one["id"] == notice_id), None)


def post(office, caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        who = office._who(book, caller)
        trip = office._trip(trip_id)
        refusal = _allowed(who, trip)
        if refusal:
            raise refusal
        body = body if isinstance(body, dict) else {}
        text = body.get("text")
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= 1000:
            raise bad_request("The notice must be 1 to 1000 characters of text.", "notice_text_bad")
        text = text.strip()
        reply_to = body.get("reply_to")
        parent = None
        if reply_to is not None:
            if isinstance(reply_to, bool) or not isinstance(reply_to, int):
                raise bad_request("`reply_to` must be the number of a notice, or null.", "reply_to_bad")
            parent = _notice(trip, reply_to)
            if parent is None or parent["text"] is None:
                raise bad_request("That notice is not on this board.", "reply_to_bad")
        number = trip.next_notice_id
        trip.next_notice_id += 1
        trip.board.append({"id": number, "at": write_time(book.now), "from_id": who.id, "text": text,
                           "reply_to": reply_to})
        wanted = [one for one in trip.board_tell if trip.lookup(one) is not None]
        if parent is not None and parent["from_id"] is not None:
            wanted.append(parent["from_id"])
        seen = set()
        for member_id in wanted:
            reader = office.record.member(member_id)
            if reader is None or not reader.active or reader.id in seen:
                continue
            if not reader.organiser and trip.lookup(reader.id) is None:
                continue
            seen.add(reader.id)
            book.rows.append(Entry(audit.BOARD, reader.id, trip.id,
                                   {"writer": who.shown_to(reader), "text": text}))
        office._did(book, who, "put up a notice", trip=trip)
        return {"id": number}


def show(office, caller, trip_id: int) -> dict:
    with office._work() as book:
        who = office._who(book, caller)
        trip = office._trip(trip_id)
        refusal = _allowed(who, trip)
        if refusal:
            raise refusal
        rows = []
        for one in trip.board:
            writer = office.record.member(one["from_id"]) if one["from_id"] is not None else None
            gone = one["text"] is None
            rows.append({"id": one["id"], "at": one["at"],
                         "name": None if gone else (writer.shown_to(who) if writer else "Former member"),
                         "text": one["text"], "reply_to": one["reply_to"],
                         "mine": not gone and one["from_id"] == who.id})
        return {"notices": rows,
                "tell": who.id in trip.board_tell and trip.lookup(who.id) is not None}


def tell(office, caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        who = office._who(book, caller)
        trip = office._trip(trip_id)
        wanted = body.get("tell") if isinstance(body, dict) else None
        if not isinstance(wanted, bool):
            raise bad_request("`tell` must be true or false.", "tell_bad")
        office._intend(book, who, "asked for notices by mail" if wanted else "stopped asking for notices by mail",
                       member=who, trip=trip)
        if trip.lookup(who.id) is None:
            raise Refusal(409, "Only someone booked on this trip can ask for its notices by mail.", "not_booked")
        if wanted and who.id not in trip.board_tell:
            trip.board_tell.append(who.id)
            office._did(book, who, "asked for notices by mail", member=who, trip=trip)
        elif not wanted and who.id in trip.board_tell:
            trip.board_tell.remove(who.id)
            office._did(book, who, "stopped asking for notices by mail", member=who, trip=trip)
        return {}


def take_down(office, caller, trip_id: int, notice_id: int) -> dict:
    with office._work() as book:
        who = office._who(book, caller)
        trip = office._trip(trip_id)
        one = _notice(trip, notice_id)
        if one is None or one["text"] is None:
            raise not_found("notice")
        if one["from_id"] != who.id and not who.organiser:
            raise Refusal(403, "Only the writer of a notice or an organiser can take it down.", "not_yours")
        writer = office.record.member(one["from_id"]) if one["from_id"] is not None else None
        one["text"], one["from_id"] = None, None
        _tidy(trip)
        office._did(book, who, "took down a notice", member=writer, trip=trip)
        return {}


def _tidy(trip) -> None:
    """A notice taken down stays only while something replies to it."""
    while True:
        replied = {one["reply_to"] for one in trip.board}
        left = [one for one in trip.board if one["text"] is not None or one["id"] in replied]
        if len(left) == len(trip.board):
            return
        trip.board[:] = left
