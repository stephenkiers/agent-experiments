"""The API: which call does what, and who may make it. No rules live here."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum

from . import auth, bookings, history, limits, mail, members, trips, validate
from .app import Unit
from .errors import Refused
from .models import Member


class Access(str, Enum):
    ANYONE = "anyone"
    MEMBER = "member"          # logged in
    ORGANISER = "organiser"


@dataclass(frozen=True)
class Request:
    unit: Unit
    body: dict[str, object]
    query: dict[str, str]
    session: str
    member: Member | None      # None only on routes open to anyone

    @property
    def caller(self) -> Member:
        """The logged-in member. Raises Refused (401) if there is none."""
        if not self.member:
            raise Refused("Please log in.", 401)
        return self.member

    def subject_id(self) -> int:
        """Whose booking is meant: the caller's, or `member_id` if an organiser says so."""
        given = self.body.get("member_id")
        if given is None:
            return self.caller.id
        member_id = validate.record_id(given, "member_id")
        if member_id == self.caller.id:
            return member_id
        if not self.caller.organiser:
            raise Refused("Only an organiser can act for another member.", 403)
        return members.get(self.unit, member_id).id

    def page(self, largest: int) -> tuple[int, int]:
        """(limit, offset) from the query string."""
        return (
            validate.count_text(self.query.get("limit"), "limit", largest, 1, largest),
            validate.count_text(self.query.get("offset"), "offset", 0, 0, limits.MAX_OFFSET))

    def id_filter(self, field: str) -> int | None:
        """An optional id in the query string. Raises Refused (400)."""
        value = self.query.get(field)
        return None if value is None else validate.id_text(value, field)


Reply = tuple[int, dict[str, object]]
Handler = Callable[..., Reply]     # (Request, *ids from the path)


@dataclass(frozen=True)
class Route:
    method: str
    pattern: re.Pattern[str]
    access: Access
    handler: Handler


ROUTES: list[Route] = []


def route(method: str, pattern: str,
          access: Access = Access.MEMBER) -> Callable[[Handler], Handler]:
    """Decorator that adds a handler to ROUTES."""
    def register(handler: Handler) -> Handler:
        ROUTES.append(Route(method, re.compile(pattern), access, handler))
        return handler
    return register


def match(method: str, path: str) -> tuple[Route, list[int]]:
    """Raises Refused: 404 for an unknown call, 400 for an id that is too long."""
    for candidate in ROUTES:
        found = candidate.method == method and candidate.pattern.fullmatch(path)
        if found:
            return candidate, [validate.id_text(g, "id") for g in found.groups()]
    raise Refused("There is nothing at that address.", 404)


def _listing(name: str, items: list[dict[str, object]], limit: int) -> Reply:
    """A page of a list. `items` was asked for with one more than `limit`."""
    return 200, {name: items[:limit], "more": len(items) > limit}


@route("POST", r"/login/request", Access.ANYONE)
def login_request(request: Request) -> Reply:
    """POST {email}. Always the same reply. Refused 400 for a bad address."""
    auth.request_link(request.unit, request.body.get("email"))
    return 200, {"message": "If that address belongs to a member, a login link is on its way."}


@route("POST", r"/login", Access.ANYONE)
def login(request: Request) -> Reply:
    """POST {token}. Refused 401 for a bad or expired link."""
    return 200, auth.log_in(request.unit, request.body.get("token"))


@route("POST", r"/logout")
def logout(request: Request) -> Reply:
    """POST {everywhere?}. Refused 401 if not logged in, 400 for a bad flag."""
    everywhere = validate.flag(request.body.get("everywhere"), "everywhere")
    auth.log_out(request.unit, request.caller, request.session, everywhere)
    return 200, {}


@route("GET", r"/me")
def me(request: Request) -> Reply:
    """The caller's own record. Refused 401 if not logged in."""
    member = request.caller
    return 200, {"member_id": member.id, "email": member.email, "name": member.name,
                 "phone": member.phone, "organiser": member.organiser}


@route("GET", r"/members", Access.ORGANISER)
def list_members(request: Request) -> Reply:
    """Organisers. A page of everyone. Refused 400 for bad paging."""
    limit, offset = request.page(limits.MEMBERS_PAGE)
    return _listing("members", members.listing(request.unit, limit + 1, offset), limit)


@route("POST", r"/members", Access.ORGANISER)
def add_member(request: Request) -> Reply:
    """Organisers. See members.add for refusals."""
    return 201, {"id": members.add(request.unit, request.caller, request.body)}


@route("PATCH", r"/members/([0-9]+)")
def change_member(request: Request, member_id: int) -> Reply:
    """See members.update for who may, and refusals."""
    members.update(request.unit, request.caller, member_id, request.body)
    return 200, {}


@route("DELETE", r"/members/([0-9]+)", Access.ORGANISER)
def remove_member(request: Request, member_id: int) -> Reply:
    """Organisers. See members.remove for refusals."""
    members.remove(request.unit, request.caller, member_id)
    return 200, {}


@route("GET", r"/trips")
def list_trips(request: Request) -> Reply:
    """A page of trips. Refused 400 for a bad query value."""
    include_past = any([validate.query_flag(request.query.get(name), name)
                        for name in ("past", "include_past")])
    limit, offset = request.page(limits.TRIPS_PAGE)
    page = trips.listing(request.unit, request.caller, include_past, limit + 1, offset)
    return _listing("trips", page, limit)


@route("POST", r"/trips", Access.ORGANISER)
def create_trip(request: Request) -> Reply:
    """Organisers. See trips.create for refusals."""
    return 201, {"id": trips.create(request.unit, request.caller, request.body)}


@route("GET", r"/trips/([0-9]+)")
def show_trip(request: Request, trip_id: int) -> Reply:
    """One trip as the caller may see it. Refused 404 if there is none."""
    trip = trips.get(request.unit, trip_id)
    return 200, trips.view(request.unit, request.caller, trip, detail=True)


@route("PATCH", r"/trips/([0-9]+)", Access.ORGANISER)
def change_trip(request: Request, trip_id: int) -> Reply:
    """Organisers. See trips.update for refusals."""
    trips.update(request.unit, request.caller, trip_id, request.body)
    return 200, {}


@route("POST", r"/trips/([0-9]+)/cancel", Access.ORGANISER)
def cancel_trip(request: Request, trip_id: int) -> Reply:
    """Organisers. See trips.cancel for refusals."""
    trips.cancel(request.unit, request.caller, trip_id, request.body.get("reason"))
    return 200, {}


@route("POST", r"/trips/([0-9]+)/signup")
def signup(request: Request, trip_id: int) -> Reply:
    """See bookings.sign_up. Refused 403 if a member acts for another or over the limit."""
    over_limit = validate.flag(request.body.get("over_limit"), "over_limit")
    if over_limit and not request.caller.organiser:
        raise Refused("Only an organiser can go over the limit.", 403)
    standing = bookings.sign_up(
        request.unit, request.caller, trips.get(request.unit, trip_id), request.subject_id(),
        request.body.get("guest_name"), over_limit)
    return 200, standing.as_reply()


@route("POST", r"/trips/([0-9]+)/accept")
def accept(request: Request, trip_id: int) -> Reply:
    """See bookings.accept. Refused 403 if a member acts for another."""
    standing = bookings.accept(request.unit, request.caller,
                               trips.get(request.unit, trip_id), request.subject_id())
    return 200, standing.as_reply()


@route("POST", r"/trips/([0-9]+)/dropout")
def dropout(request: Request, trip_id: int) -> Reply:
    """See bookings.drop_out. Refused 403 if a member acts for another."""
    guest_only = validate.flag(request.body.get("guest_only"), "guest_only")
    bookings.drop_out(request.unit, request.caller, trips.get(request.unit, trip_id),
                      request.subject_id(), guest_only)
    return 200, {}


@route("GET", r"/log", Access.ORGANISER)
def show_log(request: Request) -> Reply:
    """Organisers. A page of history. Refused 400 for a bad query value."""
    limit, offset = request.page(limits.LOG_PAGE)
    entries, more = history.page(request.unit, request.id_filter("trip_id"),
                                 request.id_filter("member_id"), limit, offset)
    return 200, {"log": entries, "more": more}


@route("GET", r"/mail/failures", Access.ORGANISER)
def mail_failures(request: Request) -> Reply:
    """Organisers. A page of mail that has not got through."""
    limit, offset = request.page(limits.FAILURES_PAGE)
    return _listing("failures", mail.failures(request.unit, limit + 1, offset), limit)
