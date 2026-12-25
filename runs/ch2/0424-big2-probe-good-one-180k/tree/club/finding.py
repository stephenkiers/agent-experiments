"""Finding a trip in the list: the extra things `GET /trips` can be asked for."""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass
from datetime import date, timedelta

from .clock import trip_date
from .refusals import Refusal, bad_request

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_WHOLE = re.compile(r"\d+")
_NUMBER = re.compile(r"-?\d+")


@dataclass
class Finding:
    first: date | None = None
    last: date | None = None
    words: list[str] | None = None
    leader: int | None = None
    free: bool = False
    limit: int | None = None
    after: int | None = None


def _day(asked: dict, key: str) -> date | None:
    if key not in asked:
        return None
    text = asked[key].strip()
    try:
        if not _DATE.fullmatch(text):
            raise ValueError
        return date.fromisoformat(text)
    except ValueError:
        raise bad_request(f"{key} must be a date written YYYY-MM-DD.", f"{key}_bad") from None


def read(asked: dict) -> Finding:
    found = Finding(first=_day(asked, "from"), last=_day(asked, "to"))
    if found.first and found.last and found.first > found.last:
        raise bad_request("from must not be later than to.", "range_bad")
    if "q" in asked:
        found.words = asked["q"].casefold().split() or None
    if "leader" in asked:
        if not _NUMBER.fullmatch(asked["leader"].strip()):
            raise bad_request("leader must be the number of a member.", "leader_bad")
        found.leader = int(asked["leader"])
    if "free" in asked:
        if asked["free"] != "1":
            raise bad_request("free must be 1.", "free_bad")
        found.free = True
    if "limit" in asked:
        text = asked["limit"].strip()
        if not (_WHOLE.fullmatch(text) and text.isascii() and 1 <= int(text) <= 100):
            raise bad_request("limit must be a whole number from 1 to 100.", "limit_bad")
        found.limit = int(text)
    if "after" in asked:
        text = asked["after"].strip()
        if not (_WHOLE.fullmatch(text) and text.isascii()):
            raise bad_request("after must be the number of a trip.", "after_bad")
        found.after = int(text)
    return found


def matches(trip, found: Finding, viewer, places) -> bool:
    if found.leader is not None and trip.leader_id != found.leader:
        return False
    if found.words:
        title, meeting = trip.title.casefold(), (trip.meeting_point or "").casefold()
        if not all(word in title or word in meeting for word in found.words):
            return False
    if found.first or found.last:
        first = trip_date(trip, viewer, places.settings.zone)
        last = first + timedelta(days=trip.days - 1)
        if (found.first and last < found.first) or (found.last and first > found.last):
            return False
    if found.free and not _would_go_at_once(trip, viewer, places):
        return False
    return True


def _would_go_at_once(trip, viewer, places) -> bool:
    """Whether signing up now, alone, would put the caller straight on the trip. Nothing is kept."""
    if trip.booking_of(viewer.id) is not None:
        return False
    trial = copy.deepcopy(trip)
    notices = len(places.notices)
    old_places = dict(places.record.old_waiting_positions)
    try:
        places.sign_up(trial, viewer, None, False)
    except Refusal:
        return False
    finally:
        del places.notices[notices:]
        places.record.old_waiting_positions.clear()
        places.record.old_waiting_positions.update(old_places)
    return trial.is_going(viewer.id)
