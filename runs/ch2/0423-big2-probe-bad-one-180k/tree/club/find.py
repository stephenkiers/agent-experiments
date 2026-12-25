"""Finding a trip: the extra things `GET /trips` can be asked for."""

from __future__ import annotations

import copy
import re

from . import meal_input
from .clock import last_day, trip_date
from .refusals import Refusal, bad_request


def _one(query: dict, key: str) -> str | None:
    values = query.get(key) or [None]
    return values[0]


def _number(text: str | None, what: str, code: str, low: int = 0, high: int | None = None) -> int | None:
    if text is None:
        return None
    if not re.fullmatch(r"\d+", text) or int(text) < low or (high is not None and int(text) > high):
        raise bad_request(f"{what} must be a whole number{' from %d to %d' % (low, high) if high else ''}.", code)
    return int(text)


class Asked:
    """What was asked for, checked before anything is listed."""

    def __init__(self, office, query: dict):
        self.first = meal_input.day(_one(query, "from"), "first day to list")
        self.last = meal_input.day(_one(query, "to"), "last day to list")
        if self.first and self.last and self.first > self.last:
            raise bad_request("The first day to list must not be after the last.", "range_bad")
        self.words = (_one(query, "q") or "").lower().split()
        self.leader = _number(_one(query, "leader"), "The leader to list", "leader_bad")
        free = _one(query, "free")
        if free is not None and free != "1":
            raise bad_request("`free` can only be 1.", "free_bad")
        self.free = free == "1"
        self.limit = _number(_one(query, "limit"), "`limit`", "limit_bad", 1, 100)
        after = _one(query, "after")
        self.after = None
        if after is not None:
            found = office.record.trips.get(int(after)) if re.fullmatch(r"\d{1,12}", after) else None
            if found is None:
                raise bad_request("`after` must be the number of a trip.", "after_bad")
            self.after = (found.starts_at, found.id)

    def meets(self, office, trip, viewer) -> bool:
        """Everything but `free`, which costs more to find out."""
        if self.after is not None and (trip.starts_at, trip.id) <= self.after:
            return False
        if self.leader is not None and trip.leader_id != self.leader:
            return False
        if self.words:
            text = f"{trip.title} {trip.meeting_point}".lower()
            if not all(word in text for word in self.words):
                return False
        if self.first or self.last:
            zone = office.settings.zone
            if self.first and last_day(trip, viewer, zone) < self.first:
                return False
            if self.last and trip_date(trip, viewer, zone).isoformat() > self.last:
                return False
        return True


def would_go_at_once(office, book, trip, viewer) -> bool:
    """Try a sign-up on a copy: the viewer, alone, with nothing kept."""
    from . import history
    if trip.lookup(viewer.id) is not None or trip.cancelled:
        return False
    settings = office.settings
    if settings.emergency_required and viewer.emergency is None:
        return False
    if not viewer.organiser and history.missing(office, book, trip, viewer):
        return False
    record = office.record
    positions, rows, alerts = dict(record.old_waiting_positions), len(book.rows), list(book.alerts)
    record.trips[trip.id] = copy.deepcopy(trip)
    try:
        return book.update_entry(record.trips[trip.id], viewer, None, False)["status"] == "going"
    except Refusal:
        return False
    finally:
        record.trips[trip.id] = trip
        record.old_waiting_positions = positions
        del book.rows[rows:]
        book.alerts[:] = alerts
