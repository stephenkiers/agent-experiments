"""Which URL does what, and who may call it."""

import re

from . import members, trips
from .errors import Refused

ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"


def _acting_for(work, user, body):
    """Organisers may act for another member by sending `member_id`."""
    member_id = body.get("member_id", user["id"])
    if member_id == user["id"]:
        return user, False
    if not user["organiser"]:
        raise Refused(403, "Only an organiser can do that for someone else.")
    return members.get_active(work, member_id), True


def _signup(work, user, body, query, trip_id):
    member, by_organiser = _acting_for(work, user, body)
    return trips.sign_up(work, trip_id, member, body, by_organiser)


def _dropout(work, user, body, query, trip_id):
    member, by_organiser = _acting_for(work, user, body)
    return trips.drop_out(work, trip_id, member, by_organiser)


def _accept(work, user, body, query, trip_id):
    member, _ = _acting_for(work, user, body)
    return trips.accept(work, trip_id, member)


def _list_trips(work, user, body, query):
    return trips.listing(work, user, include_past=query.get("past") == ["true"])


# (method, path, who, success status, handler(work, user, body, query, *ids))
ROUTES = [
    ("GET", r"/health", ANYONE, 200, lambda w, u, b, q: {"ok": True}),
    ("POST", r"/login/request", ANYONE, 200, lambda w, u, b, q: members.request_link(w, b)),
    ("POST", r"/login", ANYONE, 200, lambda w, u, b, q: members.log_in(w, b)),
    ("GET", r"/members", ORGANISER, 200, lambda w, u, b, q: members.listing(w)),
    ("POST", r"/members", ORGANISER, 201, lambda w, u, b, q: members.add(w, b)),
    ("DELETE", r"/members/(\d+)", ORGANISER, 200, lambda w, u, b, q, i: members.remove(w, i)),
    ("GET", r"/trips", MEMBER, 200, _list_trips),
    ("POST", r"/trips", ORGANISER, 201, lambda w, u, b, q: trips.create(w, b, u)),
    ("GET", r"/trips/(\d+)", MEMBER, 200,
     lambda w, u, b, q, i: trips.view(w, trips.get(w, i), u)),
    ("PATCH", r"/trips/(\d+)", ORGANISER, 200, lambda w, u, b, q, i: trips.update(w, i, b)),
    ("POST", r"/trips/(\d+)/cancel", ORGANISER, 200, lambda w, u, b, q, i: trips.cancel(w, i)),
    ("POST", r"/trips/(\d+)/signup", MEMBER, 200, _signup),
    ("POST", r"/trips/(\d+)/dropout", MEMBER, 200, _dropout),
    ("POST", r"/trips/(\d+)/accept", MEMBER, 200, _accept),
]


def handle(work, method, path, query, session, body):
    """Run one request inside the transaction `work`; returns (status, reply)."""
    for route_method, pattern, who, status, handler in ROUTES:
        match = re.fullmatch(pattern, path)
        if method != route_method or not match:
            continue
        user = None
        if who != ANYONE:
            user = members.for_session(work, session)
            if who == ORGANISER and not user["organiser"]:
                raise Refused(403, "Only an organiser can do that.")
        reply = handler(work, user, body, query, *(int(g) for g in match.groups()))
        if method != "GET":
            trips.send_due(work)  # e.g. a place taken after reminders went out
        return status, reply
    raise Refused(404, "There is nothing at that address.")
