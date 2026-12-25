"""Feedback: how a trip was, from the members who went on it.

One answer (stars 1 to 5, and perhaps a comment) per member, kept on the trip. An answer counts and
shows only while its writer is still going and is not marked absent, so marking someone absent hides
what they sent and putting the mark right brings it back. Only organisers see who wrote what; the
leader sees the answers without names, and only once three or more count.
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING

from . import notices as tell
from .clock import write_time
from .notices import Notice
from .records import Feedback, Member, Trip
from .refusals import Refusal, bad_request

if TYPE_CHECKING:
    from .office import Caller, ClubOffice

MAX_COMMENT = 1000
FEEDBACK_DAYS = 14
LOW_STARS = 2
SHOWN_FROM = 3  # answers needed before anyone but an organiser sees an average


def may_send(trip: Trip, member_id: int) -> bool:
    """Going on the trip and not marked absent."""
    booking = trip.booking_of(member_id) if trip.is_going(member_id) else None
    return booking is not None and booking.present is not False


def counted(trip: Trip) -> list[Feedback]:
    """The answers that count now, oldest first."""
    return sorted((item for item in trip.feedback if may_send(trip, item.member_id)), key=lambda item: item.at)


def stars_given(trip: Trip, member_id: int) -> int | None:
    for item in counted(trip):
        if item.member_id == member_id:
            return item.stars
    return None


def average_of(items: list[Feedback]) -> float | None:
    """One figure after the point, an exact half going up."""
    if not items:
        return None
    total, count = sum(item.stars for item in items), len(items)
    return ((20 * total + count) // (2 * count)) / 10


def _read_stars(body: dict) -> int:
    value = body.get("stars")
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 5:
        raise bad_request("The stars must be a whole number from 1 to 5.", "stars_bad")
    return value


def _read_comment(body: dict) -> str:
    value = body.get("comment")
    if value is None:
        return ""
    if not isinstance(value, str) or len(value) > MAX_COMMENT:
        raise bad_request(f"The comment must be text of up to {MAX_COMMENT} characters.", "comment_bad")
    return value


class FeedbackDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def send(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            if not may_send(trip, viewer.id):
                raise Refusal(403, "Only members going on this trip, and not marked absent, can give feedback.",
                              "feedback_not_yours")
            stars, comment = _read_stars(body), _read_comment(body)
            with self.office._refusal_logged(places, viewer, "gave stars to a trip", member=viewer, trip=trip):
                if trip.cancelled:
                    raise Refusal(409, "This trip is cancelled, so it takes no feedback.", "trip_cancelled")
                if not trip.has_started(places.now):
                    raise Refusal(409, "Feedback opens when the trip starts.", "feedback_not_open")
                last_day = (trip.starts_at.astimezone(trip.date_zone(places.settings.zone)).date()
                            + timedelta(days=FEEDBACK_DAYS))
                if places.now.astimezone(places.settings.zone).date() > last_day:
                    raise Refusal(409, f"Feedback closed {FEEDBACK_DAYS} days after the trip.", "feedback_closed")
            before = next((item for item in trip.feedback if item.member_id == viewer.id), None)
            unchanged = before is not None and (before.stars, before.comment) == (stars, comment)
            if before is not None:
                trip.feedback.remove(before)
            trip.feedback.append(Feedback(viewer.id, stars, comment, places.now))
            if stars <= LOW_STARS and not (before is not None and before.stars <= LOW_STARS):
                places.notices.append(Notice(tell.LOW_STARS, trip_id=trip.id, to_contacts=True,
                                             details={"stars": stars, "comment": comment}))
            if not unchanged:
                self.office._log(places, viewer, "gave stars to a trip", member=viewer, trip=trip, newer=True)
            return {"stars": stars, "comment": comment}

    def show(self, caller: Caller, trip_id: int) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            trip = self.office._trip(trip_id)
            leads = trip.leader_id is not None and trip.leader_id == viewer.id
            sender = may_send(trip, viewer.id)
            if not (sender or viewer.organiser or leads):
                raise Refusal(403, "Only members who went on this trip, its leader and organisers can see feedback.",
                              "feedback_not_yours")
            items = counted(trip)
            reply: dict = {"count": len(items)}
            reply["average"] = average_of(items) if viewer.organiser or len(items) >= SHOWN_FROM else None
            if viewer.organiser:
                reply["entries"] = [self._entry(places.record.member(item.member_id), item) for item in items]
            elif leads:
                shown = items if len(items) >= SHOWN_FROM else []
                shown = sorted(shown, key=lambda item: (-item.stars, item.comment.casefold(), item.comment))
                reply["entries"] = [{"stars": item.stars, "comment": item.comment} for item in shown]
            if sender:
                mine = next((item for item in items if item.member_id == viewer.id), None)
                reply["mine"] = {"stars": mine.stars, "comment": mine.comment} if mine else None
            return reply

    @staticmethod
    def _entry(member: Member | None, item: Feedback) -> dict:
        return {"member_id": item.member_id, "name": member.shown_name if member else "Former member",
                "stars": item.stars, "comment": item.comment, "at": write_time(item.at)}


def feedback_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    desk = FeedbackDesk(office)
    return [("GET", r"/trips/(\d+)/feedback", lambda caller, body, query, trip_id: desk.show(caller, trip_id)),
            ("PUT", r"/trips/(\d+)/feedback", lambda caller, body, query, trip_id: desk.send(caller, trip_id, body))]
