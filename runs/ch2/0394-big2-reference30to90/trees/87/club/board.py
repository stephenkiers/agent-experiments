"""A notice board for each trip: notices and replies from those booked on it and from organisers.

A notice taken down that has replies stays in its place without text or writer, so the replies still
make sense; once nothing is left that replies to it, it goes too. Mail of a new notice goes only to
those booked on the trip who asked (`Trip.board_tell`, which ends with the booking), and to the writer
of the notice being replied to, who need not have asked.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from . import notices as tell
from .clock import write_time
from .notices import Notice
from .records import BoardNotice, Member, Trip
from .refusals import Refusal, bad_request, not_found

if TYPE_CHECKING:
    from .office import Caller, ClubOffice

LONGEST = 1000


def may_use(trip: Trip, member: Member) -> bool:
    """Booked on the trip, going or waiting, or an organiser."""
    return member.organiser or trip.booking_of(member.id) is not None


def _has_replies(trip: Trip, notice: BoardNotice) -> bool:
    return any(item.reply_to == notice.id for item in trip.board)


def _read_text(body: dict) -> str:
    value = body.get("text")
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= LONGEST:
        raise bad_request(f"The text must be written as text of 1 to {LONGEST} characters.", "text_bad")
    return value.strip()


def _read_reply_to(trip: Trip, body: dict) -> int | None:
    value = body.get("reply_to")
    if value is None:
        return None
    target = None if isinstance(value, bool) or not isinstance(value, int) else trip.board_notice(value)
    if target is None or target.removed:
        raise bad_request("The notice to reply to must be one on this trip that has not been taken down.",
                          "reply_to_bad")
    return value


class BoardDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def _who_may_use(self, places, caller: Caller, trip_id: int) -> tuple[Member, Trip]:
        viewer = self.office._who(places, caller)
        trip = self.office._trip(trip_id)
        if not may_use(trip, viewer):
            raise Refusal(403, "Only an organiser or someone booked on this trip can use its notice board.",
                          "board_not_yours")
        return viewer, trip

    def put_up(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            writer, trip = self._who_may_use(places, caller, trip_id)
            text, reply_to = _read_text(body), _read_reply_to(trip, body)
            begun = self.office._begin(places)
            notice = BoardNotice(trip.next_board_id, places.now.replace(microsecond=0), writer.id, text, reply_to)
            trip.next_board_id += 1
            trip.board.append(notice)
            self._tell_of(places, trip, notice, writer)
            self.office._log_if_changed(places, begun, writer, "put up a notice on a trip's board", trip=trip)
            return {"id": notice.id}

    def _tell_of(self, places, trip: Trip, notice: BoardNotice, writer: Member) -> None:
        wanted = [m for m in trip.board_tell if trip.booking_of(m) is not None]
        parent = trip.board_notice(notice.reply_to) if notice.reply_to is not None else None
        if parent is not None and parent.writer_id is not None:
            wanted.append(parent.writer_id)  # even if they did not ask, while booked or an organiser
        for member_id in dict.fromkeys(wanted):
            member = self.office.record.member(member_id)
            if member is None or not member.active:
                continue
            if member.id == writer.id and member.id not in trip.board_tell:
                continue  # only one who asked for the board's notices has a copy of their own
            if member_id not in trip.board_tell and not may_use(trip, member):
                continue
            places.notices.append(Notice(tell.BOARD, member.id, trip.id,
                                         {"text": notice.text, "sender_id": writer.id}, by=writer.id))

    def show(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            viewer, trip = self._who_may_use(places, caller, trip_id)
            out = []
            for item in sorted(trip.board, key=lambda n: (n.at, n.id)):
                if item.removed:
                    out.append({"id": item.id, "at": write_time(item.at), "name": None, "text": None,
                                "reply_to": item.reply_to, "mine": False})
                    continue
                writer = self.office.record.member(item.writer_id)
                out.append({"id": item.id, "at": write_time(item.at),
                            "name": writer.name_seen_by(viewer) if writer else "Former member",
                            "text": item.text, "reply_to": item.reply_to, "mine": item.writer_id == viewer.id})
            tell_me = viewer.id in trip.board_tell and trip.booking_of(viewer.id) is not None
            return {"notices": out, "tell": tell_me}

    def take_down(self, caller: Caller, trip_id: int, notice_id: int) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            notice = trip.board_notice(notice_id)
            if notice is None or notice.removed:
                raise not_found("notice")
            if not (viewer.organiser or notice.writer_id == viewer.id):
                raise Refusal(403, "Only the writer of a notice or an organiser can take it down.",
                              "board_not_yours")
            begun = self.office._begin(places)
            if _has_replies(trip, notice):
                notice.text, notice.writer_id, notice.removed = None, None, True
            else:
                trip.board.remove(notice)
            self._tidy(trip)
            self.office._log_if_changed(places, begun, viewer, "took down a notice on a trip's board", trip=trip)
            return {}

    @staticmethod
    def _tidy(trip: Trip) -> None:
        """A notice taken down that nothing replies to any more goes, and so on up a chain of replies."""
        while True:
            gone = [item for item in trip.board if item.removed and not _has_replies(trip, item)]
            if not gone:
                return
            trip.board = [item for item in trip.board if item not in gone]

    def set_tell(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            value = body.get("tell")
            if not isinstance(value, bool):
                raise bad_request("Say true to be mailed each new notice, or false to stop.", "tell_bad")
            with self.office._refusal_logged(places, viewer, "asked about mail of a trip's board", trip=trip):
                if trip.booking_of(viewer.id) is None:
                    raise Refusal(409, "You have no booking on this trip.", "not_booked")
            begun = self.office._begin(places)
            if value and viewer.id not in trip.board_tell:
                trip.board_tell.append(viewer.id)
            if not value:
                trip.board_tell = [m for m in trip.board_tell if m != viewer.id]
            self.office._log_if_changed(places, begun, viewer, "asked about mail of a trip's board", trip=trip)
            return {"tell": value}


def board_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    desk = BoardDesk(office)
    return [
        ("POST", r"/trips/(\d+)/board", lambda caller, body, query, trip_id: (201, desk.put_up(caller, trip_id, body))),
        ("GET", r"/trips/(\d+)/board", lambda caller, body, query, trip_id: desk.show(caller, trip_id)),
        ("PUT", r"/trips/(\d+)/board/tell", lambda caller, body, query, trip_id: desk.set_tell(caller, trip_id, body)),
        ("DELETE", r"/trips/(\d+)/board/(\d+)",
         lambda caller, body, query, trip_id, notice_id: desk.take_down(caller, trip_id, notice_id)),
    ]
