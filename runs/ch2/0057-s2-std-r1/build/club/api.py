"""Turns HTTP calls into use cases: routing, input checks and JSON replies."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from http import HTTPStatus
from urllib.parse import parse_qsl, urlsplit

from club import accounts, bookings, rules, trips, validation
from club.context import Context
from club.errors import Invalid, NotFound, NotLoggedIn
from club.models import Booking, BookingStatus, Member, Trip

MAX_CONTACTS = 50

Json = str | int | bool | None | list["Json"] | dict[str, "Json"]


class Method(Enum):
    GET = "GET"
    POST = "POST"
    PATCH = "PATCH"
    DELETE = "DELETE"


@dataclass(frozen=True)
class Request:
    method: Method
    target: str
    authorization: str | None
    idempotency_key: str | None
    body: dict[str, object]


@dataclass(frozen=True)
class Reply:
    status: HTTPStatus
    body: dict[str, Json]


@dataclass(frozen=True)
class _Call:
    context: Context
    request: Request
    item_id: int
    query: dict[str, str]


_Handler = Callable[[_Call], Reply]


def _ok(body: dict[str, Json] | None = None) -> Reply:
    return Reply(HTTPStatus.OK, body or {})


def _fields(call: _Call, required: set[str], optional: set[str]) -> dict[str, object]:
    body = call.request.body
    missing = sorted(required - body.keys())
    if missing:
        raise Invalid(f"missing: {', '.join(missing)}")
    if body.keys() - required - optional:
        allowed = ", ".join(sorted(required | optional)) or "none"
        raise Invalid(f"unknown field in the request; allowed fields: {allowed}")
    return body


def _actor(call: _Call) -> Member:
    header = call.request.authorization or ""
    scheme, _, session = header.partition(" ")
    if scheme != "Bearer" or not 0 < len(session) <= 200:
        raise NotLoggedIn("please log in")
    return accounts.session_member(call.context, session)


def _organiser(call: _Call) -> Member:
    member = _actor(call)
    accounts.require_organiser(member)
    return member


def _health(_call: _Call) -> Reply:
    return _ok({"status": "ok"})


def _login_request(call: _Call) -> Reply:
    body = _fields(call, {"email"}, set())
    accounts.request_login(call.context, validation.email(body["email"], "email"))
    return _ok()


def _login(call: _Call) -> Reply:
    body = _fields(call, {"token"}, set())
    token = validation.text(body["token"], "token", 200)
    session, member = accounts.log_in(call.context, token)
    return _ok({"session": session, "member_id": member.id, "organiser": member.organiser})


def _add_member(call: _Call) -> Reply:
    _organiser(call)
    body = _fields(call, {"email", "name", "phone"}, {"organiser"})
    member_id = accounts.add_member(
        call.context,
        validation.email(body["email"], "email"),
        validation.text(body["name"], "name", validation.MAX_NAME),
        validation.phone(body["phone"]),
        validation.flag(body.get("organiser", False), "organiser"),
    )
    return Reply(HTTPStatus.CREATED, {"id": member_id})


def _remove_member(call: _Call) -> Reply:
    _organiser(call)
    _fields(call, set(), set())
    accounts.remove_member(call.context, call.item_id)
    return _ok()


def _create_trip(call: _Call) -> Reply:
    organiser = _organiser(call)
    body = _fields(call, {"title", "starts_at", "places"}, set())
    key = call.request.idempotency_key
    trip_id = trips.create(
        call.context,
        organiser,
        validation.text(body["title"], "title", validation.MAX_TITLE),
        validation.utc_time(body["starts_at"], "starts_at"),
        validation.whole_number(body["places"], "places", 1, validation.MAX_PLACES),
        None if key is None else validation.text(key, "Idempotency-Key", 100),
    )
    return Reply(HTTPStatus.CREATED, {"id": trip_id})


def _contact_ids(value: object) -> list[int]:
    if not isinstance(value, list) or len(value) > MAX_CONTACTS:
        raise Invalid(f"contacts must be a list of at most {MAX_CONTACTS} member ids")
    ids = [validation.whole_number(each, "contacts", 1, validation.MAX_ID) for each in value]
    return list(dict.fromkeys(ids))


def _change_trip(call: _Call) -> Reply:
    _organiser(call)
    body = _fields(call, set(), {"title", "starts_at", "places", "contacts"})
    change = trips.TripChange(
        title=validation.text(body["title"], "title", validation.MAX_TITLE)
        if "title" in body
        else None,
        starts_at=validation.utc_time(body["starts_at"], "starts_at")
        if "starts_at" in body
        else None,
        places=validation.whole_number(body["places"], "places", 1, validation.MAX_PLACES)
        if "places" in body
        else None,
        contacts=_contact_ids(body["contacts"]) if "contacts" in body else None,
    )
    trips.change(call.context, call.item_id, change)
    return _ok()


def _cancel_trip(call: _Call) -> Reply:
    _organiser(call)
    _fields(call, set(), set())
    trips.cancel(call.context, call.item_id)
    return _ok()


def _summary(trip: Trip, places_taken: int) -> dict[str, Json]:
    return {
        "id": trip.id,
        "title": trip.title,
        "starts_at": trip.starts_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "places": trip.places,
        "places_taken": places_taken,
        "cancelled": trip.cancelled,
    }


def _list_trips(call: _Call) -> Reply:
    _actor(call)
    past = call.query.get("past", "false")
    if past not in ("true", "false"):
        raise Invalid("past must be true or false")
    found = trips.listing(call.context, past == "true")
    return _ok({"trips": [_summary(trip, taken) for trip, taken in found]})


def _person(booking: Booking) -> Json:
    return {
        "member_id": booking.member.id,
        "name": booking.member.name,
        "phone": booking.member.phone,
        "guest_name": booking.guest_name,
    }


def _show_trip(call: _Call) -> Reply:
    viewer = _actor(call)
    found = trips.view(call.context, call.item_id)
    body = _summary(found.trip, rules.places_taken(found.bookings))
    if viewer.organiser:
        going = [each for each in found.bookings if each.status is BookingStatus.GOING]
        body["going"] = [_person(each) for each in going]
        body["waiting"] = [_person(each) for each in rules.waiting(found.bookings)]
        body["contacts"] = [*found.contact_ids]
    else:
        names = trips.names_seen_by(viewer, found.bookings)
        if names is not None:
            body["going"] = [{"name": name} for name in names]
    return _ok(body)


def _member_id(body: dict[str, object]) -> int | None:
    if "member_id" not in body:
        return None
    return validation.whole_number(body["member_id"], "member_id", 1, validation.MAX_ID)


def _standing(standing: bookings.Standing) -> Reply:
    body: dict[str, Json] = {"status": standing.status.value}
    if standing.position is not None:
        body["position"] = standing.position
    return _ok(body)


def _sign_up(call: _Call) -> Reply:
    actor = _actor(call)
    body = _fields(call, set(), {"member_id", "guest_name"})
    guest: bookings.GuestRequest = bookings.GuestChange.KEEP
    if "guest_name" in body:
        raw = body["guest_name"]
        guest = None if raw is None else validation.text(raw, "guest_name", validation.MAX_NAME)
    return _standing(bookings.sign_up(call.context, actor, call.item_id, _member_id(body), guest))


def _drop_out(call: _Call) -> Reply:
    actor = _actor(call)
    body = _fields(call, set(), {"member_id"})
    bookings.drop_out(call.context, actor, call.item_id, _member_id(body))
    return _ok()


def _accept(call: _Call) -> Reply:
    actor = _actor(call)
    body = _fields(call, set(), {"member_id"})
    return _standing(bookings.accept(call.context, actor, call.item_id, _member_id(body)))


_ROUTES: tuple[tuple[Method, re.Pattern[str], _Handler], ...] = tuple(
    (method, re.compile(pattern.replace("{id}", r"(?P<id>[0-9]{1,12})")), handler)
    for method, pattern, handler in (
        (Method.GET, "/health", _health),
        (Method.POST, "/login/request", _login_request),
        (Method.POST, "/login", _login),
        (Method.POST, "/members", _add_member),
        (Method.DELETE, "/members/{id}", _remove_member),
        (Method.POST, "/trips", _create_trip),
        (Method.GET, "/trips", _list_trips),
        (Method.GET, "/trips/{id}", _show_trip),
        (Method.PATCH, "/trips/{id}", _change_trip),
        (Method.POST, "/trips/{id}/cancel", _cancel_trip),
        (Method.POST, "/trips/{id}/signup", _sign_up),
        (Method.POST, "/trips/{id}/dropout", _drop_out),
        (Method.POST, "/trips/{id}/accept", _accept),
    )
)


def handle(context: Context, request: Request) -> Reply:
    """Carry out one call.

    Raises Refused for a call that is turned down (including NotFound for an unknown
    path), and ClockError, StoredDataError, OSError or sqlite3.Error on failure.
    """
    parts = urlsplit(request.target)
    for method, pattern, handler in _ROUTES:
        match = pattern.fullmatch(parts.path)
        if match and method is request.method:
            item_id = int(match.groupdict().get("id", "0"))
            query = dict(parse_qsl(parts.query[:200]))
            return handler(_Call(context, request, item_id, query))
    raise NotFound("no such endpoint")
