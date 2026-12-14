"""The JSON API: which call does what, and who may make it."""

import logging
import re
import secrets
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum, auto

from club import accounts, bookings, payloads, trips, validation, views
from club.action import Action
from club.app import App
from club.clock import ClockError
from club.errors import Refusal, Refused
from club.models import Member
from club.views import JsonObject

MAX_BODY_BYTES = 16_384
_MAX_REQUEST_KEY = 100

_STATUS = {
    Refusal.INVALID: 400,
    Refusal.NOT_LOGGED_IN: 401,
    Refusal.NOT_ALLOWED: 403,
    Refusal.NOT_FOUND: 404,
    Refusal.CONFLICT: 409,
    Refusal.TOO_LARGE: 413,
}

_log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Request:
    method: str
    path: str
    query: str = ""
    authorization: str | None = None
    idempotency_key: str | None = None
    body: bytes = b""


@dataclass(frozen=True)
class Response:
    status: int
    body: JsonObject


@dataclass(frozen=True)
class Call:
    """A routed request inside its transaction."""

    action: Action
    request: Request
    body: dict[str, object]
    target: int  # the id in the path, or 0 where the path has none
    caller: Member | None

    @property
    def member(self) -> Member:
        if self.caller is None:
            raise Refused(Refusal.NOT_LOGGED_IN, "please log in")
        return self.caller


class Access(Enum):
    ANYONE = auto()
    MEMBER = auto()
    ORGANISER = auto()


@dataclass(frozen=True)
class Route:
    method: str
    path: re.Pattern[str]
    access: Access
    run: Callable[[Call], Response]


def _health(call: Call) -> Response:
    return Response(200, {"status": "ok"})


def _request_link(call: Call) -> Response:
    accounts.request_login_link(call.action, payloads.login_request(call.body))
    return Response(200, {})


def _log_in(call: Call) -> Response:
    session = accounts.log_in(call.action, payloads.login(call.body))
    return Response(
        200,
        {
            "session": session.token,
            "member_id": session.member.id,
            "organiser": session.member.organiser,
        },
    )


def _add_member(call: Call) -> Response:
    member_id = accounts.add_member(call.action, payloads.new_member(call.body))
    return Response(201, {"id": member_id})


def _remove_member(call: Call) -> Response:
    payloads.only(call.body)
    accounts.remove_member(call.action, call.target)
    return Response(200, {})


def _create_trip(call: Call) -> Response:
    key = call.request.idempotency_key
    if key is not None:
        key = validation.text(key, "Idempotency-Key", _MAX_REQUEST_KEY)
    trip_id = trips.create_trip(call.action, call.member, payloads.new_trip(call.body), key)
    return Response(201, {"id": trip_id})


def _change_trip(call: Call) -> Response:
    trips.change_trip(call.action, call.target, payloads.trip_change(call.body))
    return Response(200, {})


def _cancel_trip(call: Call) -> Response:
    payloads.only(call.body)
    trips.cancel_trip(call.action, call.target)
    return Response(200, {})


def _list_trips(call: Call) -> Response:
    if call.request.query not in ("", "include_past=true", "include_past=false"):
        raise validation.invalid("the only query is include_past=true or false")
    found = trips.list_trips(call.action, call.request.query == "include_past=true")
    return Response(
        200,
        {"trips": [views.trip_summary(t, call.action.tx.bookings(t.id)) for t in found]},
    )


def _show_trip(call: Call) -> Response:
    trip = call.action.trip(call.target)
    return Response(200, views.trip_detail(call.action, trip, call.member))


def _subject(call: Call) -> int:
    """Whose booking the call is about: the caller, or whom an organiser names."""
    named = payloads.member_id(call.body)
    if named is None or named == call.member.id:
        return call.member.id
    if not call.member.organiser:
        raise Refused(Refusal.NOT_ALLOWED, "only an organiser can act for someone else")
    return named


def _sign_up(call: Call) -> Response:
    payloads.only(call.body, "guest_name", "member_id")
    result = bookings.sign_up(call.action, call.target, _subject(call), payloads.guest(call.body))
    return Response(200, views.standing(result))


def _drop_out(call: Call) -> Response:
    payloads.only(call.body, "member_id")
    bookings.drop_out(call.action, call.target, _subject(call))
    return Response(200, {})


def _accept(call: Call) -> Response:
    payloads.only(call.body)
    result = bookings.accept(call.action, call.target, call.member.id)
    return Response(200, views.standing(result))


def _route(method: str, path: str, access: Access, run: Callable[[Call], Response]) -> Route:
    return Route(method, re.compile(path.replace("{id}", "([0-9]{1,15})")), access, run)


_ROUTES = (
    _route("GET", "/health", Access.ANYONE, _health),
    _route("POST", "/login/request", Access.ANYONE, _request_link),
    _route("POST", "/login", Access.ANYONE, _log_in),
    _route("POST", "/members", Access.ORGANISER, _add_member),
    _route("DELETE", "/members/{id}", Access.ORGANISER, _remove_member),
    _route("POST", "/trips", Access.ORGANISER, _create_trip),
    _route("GET", "/trips", Access.MEMBER, _list_trips),
    _route("GET", "/trips/{id}", Access.MEMBER, _show_trip),
    _route("PATCH", "/trips/{id}", Access.ORGANISER, _change_trip),
    _route("POST", "/trips/{id}/cancel", Access.ORGANISER, _cancel_trip),
    _route("POST", "/trips/{id}/signup", Access.MEMBER, _sign_up),
    _route("POST", "/trips/{id}/dropout", Access.MEMBER, _drop_out),
    _route("POST", "/trips/{id}/accept", Access.MEMBER, _accept),
)


def new_request_id() -> str:
    return secrets.token_hex(6)


def error_response(status: int, message: str, request_id: str) -> Response:
    return Response(status, {"error": message, "request_id": request_id})


class Api:
    def __init__(self, app: App) -> None:
        self._app = app

    def handle(self, request: Request) -> Response:
        """Answer one request. Refusals and storage faults come back as error replies."""
        request_id = new_request_id()
        try:
            response = self._dispatch(request, request_id)
        except Refused as refused:
            response = error_response(_STATUS[refused.reason], refused.message, request_id)
        except (sqlite3.Error, OSError, ClockError):
            _log.exception("request %s failed", request_id)
            response = error_response(
                503, "the service could not finish this; please try again", request_id
            )
        except BaseException:
            # A bug: record which request hit it, and let it surface.
            _log.error("request %s crashed", request_id)
            raise
        _log.info(
            "request %s: %s %r -> %d",
            request_id,
            request.method,
            request.path[:200],
            response.status,
        )
        return response

    def _dispatch(self, request: Request, request_id: str) -> Response:
        route, target = _find_route(request)
        if route is None:
            return error_response(target, "no such call", request_id)
        if len(request.body) > MAX_BODY_BYTES:
            raise Refused(Refusal.TOO_LARGE, "the body is too big")
        with self._app.action() as action:
            caller = _caller(action, request, route.access)
            body = payloads.json_object(request.body)
            return route.run(Call(action, request, body, target, caller))


def _find_route(request: Request) -> tuple[Route | None, int]:
    """The route and path id; or no route and the status to refuse with."""
    status = 404
    for route in _ROUTES:
        match = route.path.fullmatch(request.path)
        if match is None:
            continue
        if route.method == request.method:
            return route, int(match.group(1)) if match.groups() else 0
        status = 405
    return None, status


def _caller(action: Action, request: Request, access: Access) -> Member | None:
    if access is Access.ANYONE:
        return None
    scheme, _, token = (request.authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise Refused(Refusal.NOT_LOGGED_IN, "please log in")
    member = accounts.authenticate(action, token.strip())
    if access is Access.ORGANISER and not member.organiser:
        raise Refused(Refusal.NOT_ALLOWED, "only an organiser can do this")
    return member
