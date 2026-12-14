"""The endpoints: who may call each one and what it does."""

import re
from dataclasses import dataclass

from . import auth, bookings, members, trips, validate
from .errors import Refused

ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ROUTES = []


@dataclass
class Request:
    body: dict
    query: dict
    user: object = None  # the logged-in member's row


def route(method, pattern, access):
    def register(handler):
        path = re.compile(pattern.replace("{id}", r"([0-9]{1,15})"))
        ROUTES.append((method, path, access, handler))
        return handler
    return register


def handle(ctx, method, path, session, body, query):
    """Return (status, reply) for one request."""
    allowed_methods = False
    for route_method, pattern, access, handler in ROUTES:
        match = pattern.fullmatch(path)
        if not match:
            continue
        if route_method != method:
            allowed_methods = True
            continue
        request = Request(body, query)
        if access != ANYONE:
            request.user = auth.member_for_session(ctx, session)
            if access == ORGANISER and not request.user["organiser"]:
                raise Refused(403, "Only an organiser can do that")
        return handler(ctx, request, *map(int, match.groups()))
    if allowed_methods:
        raise Refused(405, "That method is not allowed here")
    raise Refused(404, "Not found")


@route("GET", "/health", ANYONE)
def health(ctx, request):
    return 200, {"ok": True}


@route("POST", "/login/request", ANYONE)
def request_login(ctx, request):
    auth.request_link(ctx, validate.email(request.body.get("email")))
    return 200, {}


@route("POST", "/login", ANYONE)
def log_in(ctx, request):
    return 200, auth.log_in(ctx, request.body.get("token"))


@route("GET", "/members", ORGANISER)
def list_members(ctx, request):
    return 200, {"members": members.listing(ctx)}


@route("POST", "/members", ORGANISER)
def add_member(ctx, request):
    body = request.body
    member_id = members.add(ctx, body.get("email"), body.get("name"), body.get("phone"),
                            body.get("organiser", False))
    return 201, {"id": member_id}


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(ctx, request, member_id):
    members.remove(ctx, member_id)
    return 200, {}


@route("GET", "/trips", MEMBER)
def list_trips(ctx, request):
    include_past = request.query.get("past") in ("1", "true")
    return 200, {"trips": trips.listing(ctx, request.user, include_past)}


@route("POST", "/trips", ORGANISER)
def create_trip(ctx, request):
    return 201, {"id": trips.create(ctx, request.user, request.body)}


@route("GET", "/trips/{id}", MEMBER)
def show_trip(ctx, request, trip_id):
    return 200, trips.detail(ctx, request.user, trip_id)


@route("PATCH", "/trips/{id}", ORGANISER)
def change_trip(ctx, request, trip_id):
    trips.change(ctx, trip_id, request.body)
    return 200, trips.detail(ctx, request.user, trip_id)


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(ctx, request, trip_id):
    trips.cancel(ctx, trip_id)
    return 200, {}


def _subject(ctx, request):
    """Whose booking is meant: the caller's, or one an organiser names with member_id."""
    member_id = request.body.get("member_id")
    if member_id is None or member_id == request.user["id"]:
        return request.user, False
    if not request.user["organiser"]:
        raise Refused(403, "Only an organiser can do that for someone else")
    member = members.get(ctx, validate.integer(member_id, "member_id"))
    if not member["active"]:
        raise Refused(409, "That person has been removed from the club")
    return member, True


@route("POST", "/trips/{id}/signup", MEMBER)
def sign_up(ctx, request, trip_id):
    member, by_organiser = _subject(ctx, request)
    guest_name = request.body.get("guest_name", bookings.UNCHANGED)
    return 200, bookings.sign_up(ctx, trip_id, member, guest_name, by_organiser)


@route("POST", "/trips/{id}/dropout", MEMBER)
def drop_out(ctx, request, trip_id):
    member, by_organiser = _subject(ctx, request)
    bookings.drop_out(ctx, trip_id, member, by_organiser)
    return 200, {}


@route("POST", "/trips/{id}/accept", MEMBER)
def accept(ctx, request, trip_id):
    member, by_organiser = _subject(ctx, request)
    return 200, bookings.accept(ctx, trip_id, member, by_organiser)
