"""The club fund: a little of every trip's costs, worked out as one cost by an organiser."""

from __future__ import annotations

from decimal import Decimal

from .ledger import CATEGORIES
from .refusals import bad_request, organisers_only
from .settings import good_percent


def routes(office):
    return [
        ("POST", r"/trips/(\d+)/fund", lambda caller, body, query, trip_id: put(office, caller, int(trip_id), body)),
    ]


def _plain(value):
    """The percent as a whole number when it is one."""
    shown = Decimal(str(value))
    return int(shown) if shown == shown.to_integral_value() else float(shown)


def _percent(office, body: dict):
    given = body.get("percent")
    if given is None:
        given = office.settings.fund_percent
        if given is None:
            raise bad_request("The club has no fund percent, so please give the percent.", "percent_required")
    if not good_percent(given):
        raise bad_request("The percent must be a number above 0 and up to 100 with at most one figure "
                          "after the point.", "percent_bad")
    return _plain(given)


def _leave_out(body: dict) -> list:
    given = body.get("leave_out")
    if given is None:
        return []
    if not isinstance(given, list) or any(not isinstance(one, str) or one not in CATEGORIES for one in given):
        raise bad_request("The categories to leave out must be a list of: " + ", ".join(CATEGORIES) + ".",
                          "leave_out_bad")
    return list(given)


def put(office, caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        who = office._who(book, caller)
        trip = office._trip(trip_id)
        if not who.organiser:
            raise organisers_only()
        if not isinstance(body, dict):
            body = {}
        percent = _percent(office, body)
        leave_out = _leave_out(body)
        held_by = body.get("held_by")
        holder = None
        if isinstance(held_by, int) and not isinstance(held_by, bool):
            holder = office.record.member(held_by)
        if holder is None or not holder.active:
            raise bad_request("Please say which member holds the fund, by their member number.", "held_by_bad")
        office._intend(book, who, "worked out the club fund", trip=trip)
        reply, changed = office._timetable(book).fund_slot(trip, who, percent, holder.id, leave_out)
        if changed:
            office._did(book, who, "worked out the club fund", trip=trip)
        return reply
