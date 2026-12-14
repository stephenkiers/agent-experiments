"""Every endpoint: who may call it and what it does.

Each handler takes (app, request) and returns (status, reply).
"""
from dataclasses import dataclass
from typing import Optional

from . import bookings, members, trips
from .errors import ApiError
from .fields import whole_number

ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ROUTES = []


@dataclass
class Request:
    data: dict              # the JSON body
    query: dict             # the query string
    ids: list               # numbers taken from the path
    user: Optional[object]  # the logged-in member's row


def route(method, path, who=MEMBER):
    def register(handler):
        ROUTES.append((method, path.strip("/").split("/"), who, handler))
        return handler
    return register


def _subject(app, req):
    """Whom a sign-up, drop-out or acceptance is for: yourself, or, for organisers, `member_id`."""
    member_id = req.data.get("member_id", req.user["id"])
    member_id = whole_number(member_id, "member_id")
    if member_id != req.user["id"] and not req.user["organiser"]:
        raise ApiError(403, "Only an organiser can do that for someone else.")
    return members.get(app, member_id), member_id != req.user["id"]


@route("GET", "/health", ANYONE)
def health(app, req):
    return 200, {"status": "ok"}


@route("POST", "/login/request", ANYONE)
def request_login(app, req):
    return 200, members.request_login(app, req.data)


@route("POST", "/login", ANYONE)
def login(app, req):
    return 200, members.login(app, req.data)


@route("GET", "/me")
def me(app, req):
    return 200, members.public(req.user)


@route("GET", "/members", ORGANISER)
def list_members(app, req):
    rows = app.all("SELECT * FROM members WHERE active ORDER BY name COLLATE NOCASE, id")
    return 200, {"members": [members.public(m) for m in rows]}


@route("POST", "/members", ORGANISER)
def add_member(app, req):
    return 201, {"id": members.add(app, req.data)}


@route("PATCH", "/members/{id}")
def update_member(app, req):
    return 200, members.update(app, req.user, req.ids[0], req.data)


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(app, req):
    members.remove(app, req.ids[0])
    return 200, {}


@route("GET", "/trips")
def list_trips(app, req):
    include_past = req.query.get("include_past") in ("true", "1")
    return 200, trips.listing(app, req.user, include_past)


@route("POST", "/trips", ORGANISER)
def create_trip(app, req):
    return 201, {"id": trips.create(app, req.user, req.data)}


@route("GET", "/trips/{id}")
def show_trip(app, req):
    return 200, trips.detail(app, req.user, req.ids[0])


@route("PATCH", "/trips/{id}", ORGANISER)
def update_trip(app, req):
    trips.update(app, req.ids[0], req.data)
    return 200, trips.detail(app, req.user, req.ids[0])


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(app, req):
    trips.cancel(app, req.ids[0])
    return 200, {}


@route("POST", "/trips/{id}/signup")
def sign_up(app, req):
    trip = bookings.get_trip(app, req.ids[0])
    member, by_organiser = _subject(app, req)
    return 200, bookings.sign_up(app, trip, member, req.data, by_organiser)


@route("POST", "/trips/{id}/dropout")
def drop_out(app, req):
    trip = bookings.get_trip(app, req.ids[0])
    member, by_organiser = _subject(app, req)
    bookings.drop_out(app, trip, member, by_organiser)
    return 200, {}


@route("POST", "/trips/{id}/accept")
def accept(app, req):
    trip = bookings.get_trip(app, req.ids[0])
    member, by_organiser = _subject(app, req)
    return 200, bookings.accept(app, trip, member["id"], by_organiser)
