"""The routes: who may call each, and which operation it runs."""
import re

from . import bookings, members, trips
from .errors import Refused

PUBLIC, MEMBER, ORGANISER = range(3)
_ROUTES = []


def route(method, pattern, who=MEMBER):
    def register(handler):
        _ROUTES.append((method, re.compile(pattern.replace("{id}", r"(\d{1,15})")), who, handler))
        return handler
    return register


def dispatch(ctx, method, path, query, body, session):
    """Run one request and return (status, reply)."""
    known_path = False
    for wanted, pattern, who, handler in _ROUTES:
        match = pattern.fullmatch(path)
        if not match:
            continue
        known_path = True
        if method != wanted:
            continue
        actor = None
        if who != PUBLIC:
            actor = members.for_session(ctx, session)
            if who == ORGANISER and not actor["organiser"]:
                raise Refused(403, "Only organisers can do that.")
        reply = handler(ctx, actor, *map(int, match.groups()), body=body, query=query)
        return reply if isinstance(reply, tuple) else (200, reply)
    if known_path:
        raise Refused(405, "That method is not supported here.")
    raise Refused(404, "Not found.")


@route("GET", "/health", PUBLIC)
def health(ctx, actor, **_):
    return {"ok": True}


@route("POST", "/login/request", PUBLIC)
def login_request(ctx, actor, body, **_):
    members.request_login(ctx, body.get("email"))
    return {"message": "If that address belongs to a member, we have emailed a login link."}


@route("POST", "/login", PUBLIC)
def login(ctx, actor, body, **_):
    return members.log_in(ctx, body.get("token"))


@route("GET", "/me")
def me(ctx, actor, **_):
    return members.public(actor)


@route("GET", "/members", ORGANISER)
def list_members(ctx, actor, **_):
    return {"members": members.everyone(ctx)}


@route("POST", "/members", ORGANISER)
def add_member(ctx, actor, body, **_):
    return 201, {"id": members.add(ctx, body)}


@route("PATCH", "/members/{id}")
def change_member(ctx, actor, member_id, body, **_):
    members.change(ctx, actor, member_id, body)
    return {}


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(ctx, actor, member_id, **_):
    members.switch_off(ctx, actor, member_id)
    return {}


@route("GET", "/trips")
def list_trips(ctx, actor, query, **_):
    include_past = query.get("past", [""])[-1].lower() in ("1", "true", "yes")
    return {"trips": trips.listing(ctx, actor, include_past)}


@route("POST", "/trips", ORGANISER)
def create_trip(ctx, actor, body, **_):
    return 201, {"id": trips.create(ctx, actor, body)}


@route("GET", "/trips/{id}")
def show_trip(ctx, actor, trip_id, **_):
    return trips.detail(ctx, trip_id, actor)


@route("PATCH", "/trips/{id}", ORGANISER)
def change_trip(ctx, actor, trip_id, body, **_):
    trips.change(ctx, trip_id, body)
    return {}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(ctx, actor, trip_id, **_):
    trips.cancel(ctx, trip_id)
    return {}


def _subject(ctx, actor, body):
    """The member a booking call is about, and whether an organiser is acting for them."""
    member_id = body.get("member_id")
    if member_id is None or member_id == actor["id"]:
        return actor, False
    if not actor["organiser"]:
        raise Refused(403, "Only organisers can act for another member.")
    return members.get(ctx, member_id), True


@route("POST", "/trips/{id}/signup")
def sign_up(ctx, actor, trip_id, body, **_):
    trip = trips.get(ctx, trip_id)
    member, on_behalf = _subject(ctx, actor, body)
    return bookings.sign_up(ctx, trip, member, body.get("guest_name"), on_behalf)


@route("POST", "/trips/{id}/dropout")
def drop_out(ctx, actor, trip_id, body, **_):
    trip = trips.get(ctx, trip_id)
    member, on_behalf = _subject(ctx, actor, body)
    if body.get("guest_only", False) is not False:
        if body["guest_only"] is not True:
            raise Refused(400, "guest_only must be true or false")
        bookings.remove_guest(ctx, trip, member, on_behalf)
    else:
        bookings.drop_out(ctx, trip, member, on_behalf)
    return {}


@route("POST", "/trips/{id}/accept")
def accept(ctx, actor, trip_id, body, **_):
    trip = trips.get(ctx, trip_id)
    member, _on_behalf = _subject(ctx, actor, body)
    return bookings.accept(ctx, trip, member)
