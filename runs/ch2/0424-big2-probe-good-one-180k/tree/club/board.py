"""A notice board for each trip: notices and replies, and the mail that tells people about them."""

from __future__ import annotations

from . import notices as tell
from .clock import write_time
from .notices import Notice
from .refusals import bad_request
from .records import ClubRecord, Member, Trip

MAX_TEXT = 1000


def name_for(viewer: Member, member: Member) -> str:
    """As in views: full for organisers and oneself, otherwise short (kept here to avoid an import loop)."""
    return member.name if viewer.organiser or viewer.id == member.id else member.short_name


def may_use(trip: Trip, member: Member) -> bool:
    return member.organiser or trip.booking_of(member.id) is not None


def check_text(body: object) -> str:
    text = body.get("text") if isinstance(body, dict) else None
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= MAX_TEXT:
        raise bad_request("The text must be 1 to 1000 characters.", "text_bad")
    return text.strip()


def check_reply_to(trip: Trip, body: dict) -> int | None:
    wanted = body.get("reply_to")
    if wanted is None:
        return None
    if isinstance(wanted, bool) or not isinstance(wanted, int) or find(trip, wanted, shown_only=True) is None:
        raise bad_request("reply_to must be a notice on this trip that is still up, or null.", "reply_to_bad")
    return wanted


def find(trip: Trip, notice_id: int, shown_only: bool = False) -> dict | None:
    found = next((n for n in trip.board if n["id"] == notice_id), None)
    if found is not None and shown_only and found["text"] is None:
        return None
    return found


def put_up(record: ClubRecord, trip: Trip, writer: Member, text: str, reply_to: int | None, now,
           notices: list[Notice]) -> int:
    trip.board_made = max([trip.board_made] + [n["id"] for n in trip.board]) + 1
    number = trip.board_made
    trip.board.append({"id": number, "at": write_time(now), "member_id": writer.id, "text": text,
                       "reply_to": reply_to})
    readers = [m for m in trip.board_tell if trip.booking_of(m) is not None]
    if reply_to is not None:
        parent = find(trip, reply_to)
        parent_writer = record.member(parent["member_id"]) if parent and parent["member_id"] is not None else None
        if parent_writer is not None and may_use(trip, parent_writer) and parent_writer.id not in readers:
            readers.append(parent_writer.id)
    for member_id in readers:
        reader = record.member(member_id)
        if reader is None or not reader.active or reader.forgotten:
            continue
        notices.append(Notice(tell.BOARD, reader.id, trip.id, {"text": text, "sender": name_for(reader, writer)}))
    return number


def take_down(trip: Trip, notice_id: int) -> None:
    """Gone if nobody replied; otherwise it stays in its place without text and name."""
    notice = find(trip, notice_id)
    if notice is None:
        return
    if any(n["reply_to"] == notice_id for n in trip.board):
        notice["text"], notice["member_id"] = None, None
        return
    trip.board.remove(notice)
    if notice["reply_to"] is not None:
        parent = find(trip, notice["reply_to"])
        if parent is not None and parent["text"] is None:
            take_down(trip, parent["id"])


def view(record: ClubRecord, trip: Trip, viewer: Member) -> dict:
    notices = []
    for n in trip.board:
        writer = record.member(n["member_id"]) if n["member_id"] is not None else None
        if n["text"] is None:
            name = None
        else:
            name = name_for(viewer, writer) if writer else "Former member"
        notices.append({"id": n["id"], "at": n["at"], "name": name, "text": n["text"], "reply_to": n["reply_to"],
                        "mine": n["member_id"] == viewer.id})
    return {"notices": notices, "tell": viewer.id in trip.board_tell and trip.booking_of(viewer.id) is not None}


def end_requests_without_booking(record: ClubRecord) -> None:
    for trip in record.trips.values():
        if trip.board_tell:
            trip.board_tell = [m for m in trip.board_tell if trip.booking_of(m) is not None]
