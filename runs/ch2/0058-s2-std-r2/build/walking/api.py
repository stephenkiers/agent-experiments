"""HTTP: reads and checks requests, calls the club's operations, writes JSON replies."""

import json
import logging
import re
import secrets
import socket
import sqlite3
import threading
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from walking import validate, views
from walking.accounts import Accounts
from walking.clock import ClockError
from walking.domain import Member, Reason, Refused
from walking.outbox import Outbox
from walking.trips import TripChange, Trips, Unchanged
from walking.views import JsonObject

_log = logging.getLogger("walking")

_LARGEST_BODY = 16_384
_MOST_CONNECTIONS = 64
_STATUS = {
    Reason.INVALID: 400,
    Reason.UNAUTHENTICATED: 401,
    Reason.FORBIDDEN: 403,
    Reason.NOT_FOUND: 404,
    Reason.CONFLICT: 409,
}


class Access(StrEnum):
    ANYONE = "anyone"
    MEMBER = "member"
    ORGANISER = "organiser"


@dataclass(frozen=True)
class Request:
    body: dict[str, object]
    query: dict[str, list[str]]
    ids: list[int]
    idempotency_key: str | None
    caller: Member | None

    def member(self) -> Member:
        """The logged-in caller. Precondition: the route requires a login."""
        if self.caller is None:
            raise AssertionError("route used the caller without requiring a login")
        return self.caller

    def only(self, *fields: str) -> None:
        """Raises Refused (INVALID) if the body has any other field."""
        unknown = sorted(set(self.body) - set(fields))
        if unknown:
            raise validate.invalid(f"unknown fields: {', '.join(unknown)[:200]}")

    def named_member_id(self) -> int | None:
        """The `member_id` an organiser sends. Raises Refused (INVALID) if not an id."""
        if "member_id" not in self.body:
            return None
        return validate.whole_number(self.body["member_id"], "member_id", 1, 10**12)


@dataclass(frozen=True)
class Reply:
    status: int
    body: JsonObject


Handler = Callable[[Request], Reply]


@dataclass(frozen=True)
class Route:
    method: str
    path: re.Pattern[str]
    access: Access
    handler: Handler


class Api:
    """The endpoints. Handlers raise Refused for bad or disallowed requests."""

    def __init__(self, accounts: Accounts, trips: Trips) -> None:
        self._accounts = accounts
        self._trips = trips
        number = r"(\d{1,12})"
        table: list[tuple[str, str, Access, Handler]] = [
            ("GET", "/health", Access.ANYONE, self._health),
            ("POST", "/login/request", Access.ANYONE, self._request_login),
            ("POST", "/login", Access.ANYONE, self._log_in),
            ("POST", "/members", Access.ORGANISER, self._add_member),
            ("DELETE", f"/members/{number}", Access.ORGANISER, self._remove_member),
            ("POST", "/trips", Access.ORGANISER, self._create_trip),
            ("GET", "/trips", Access.MEMBER, self._list_trips),
            ("GET", f"/trips/{number}", Access.MEMBER, self._show_trip),
            ("PATCH", f"/trips/{number}", Access.ORGANISER, self._change_trip),
            ("POST", f"/trips/{number}/cancel", Access.ORGANISER, self._cancel_trip),
            ("POST", f"/trips/{number}/signup", Access.MEMBER, self._sign_up),
            ("POST", f"/trips/{number}/accept", Access.MEMBER, self._accept),
            ("POST", f"/trips/{number}/dropout", Access.MEMBER, self._drop_out),
        ]
        self.routes = [Route(m, re.compile(p, re.ASCII), a, h) for m, p, a, h in table]

    def authorise(self, access: Access, authorization: str) -> Member | None:
        """Check the Authorization header against what a route needs.

        Raises Refused (UNAUTHENTICATED or FORBIDDEN).
        """
        if access is Access.ANYONE:
            return None
        scheme, _, session = authorization.partition(" ")
        if scheme != "Bearer" or not 1 <= len(session) <= 200:
            raise Refused(Reason.UNAUTHENTICATED, "log in first")
        member = self._accounts.member_for_session(session)
        if access is Access.ORGANISER and not member.organiser:
            raise Refused(Reason.FORBIDDEN, "only organisers can do that")
        return member

    def _health(self, request: Request) -> Reply:  # noqa: ARG002 - every Handler takes one
        return Reply(200, {"status": "ok"})

    def _request_login(self, request: Request) -> Reply:
        request.only("email")
        self._accounts.request_login(validate.email(request.body.get("email")))
        return Reply(200, {})

    def _log_in(self, request: Request) -> Reply:
        request.only("token")
        token = validate.text(request.body.get("token"), "token", 200)
        session, member = self._accounts.log_in(token)
        return Reply(
            200, {"session": session, "member_id": member.id, "organiser": member.organiser}
        )

    def _add_member(self, request: Request) -> Reply:
        request.only("email", "name", "phone", "organiser")
        member_id = self._accounts.add_member(
            validate.email(request.body.get("email")),
            validate.text(request.body.get("name"), "name", 100),
            validate.phone(request.body.get("phone")),
            validate.flag(request.body.get("organiser", False), "organiser"),
        )
        return Reply(201, {"id": member_id})

    def _remove_member(self, request: Request) -> Reply:
        request.only()
        self._accounts.remove_member(request.ids[0])
        return Reply(200, {})

    def _create_trip(self, request: Request) -> Reply:
        request.only("title", "starts_at", "places")
        key = request.idempotency_key
        trip_id = self._trips.create(
            request.member(),
            validate.text(request.body.get("title"), "title", 200),
            validate.instant(request.body.get("starts_at"), "starts_at"),
            validate.whole_number(request.body.get("places"), "places", 1, 1000),
            None if key is None else validate.text(key, "Idempotency-Key", 200),
        )
        return Reply(201, {"id": trip_id})

    def _change_trip(self, request: Request) -> Reply:
        request.only("title", "starts_at", "places", "contacts")
        body = request.body
        if not body:
            raise validate.invalid("nothing to change")
        contacts: list[int] | None = None
        if "contacts" in body:
            raw = body["contacts"]
            if not isinstance(raw, list) or len(raw) > 50:
                raise validate.invalid("contacts must be a list of at most 50 member ids")
            contacts = [validate.whole_number(item, "contacts", 1, 10**12) for item in raw]
        change = TripChange(
            title=validate.text(body["title"], "title", 200) if "title" in body else None,
            starts_at=(
                validate.instant(body["starts_at"], "starts_at") if "starts_at" in body else None
            ),
            places=(
                validate.whole_number(body["places"], "places", 1, 1000)
                if "places" in body
                else None
            ),
            contacts=contacts,
        )
        self._trips.change(request.ids[0], change)
        return Reply(200, {})

    def _cancel_trip(self, request: Request) -> Reply:
        request.only()
        self._trips.cancel(request.ids[0])
        return Reply(200, {})

    def _list_trips(self, request: Request) -> Reply:
        past = request.query.get("past", ["false"])
        if set(request.query) - {"past"} or past not in (["true"], ["false"]):
            raise validate.invalid("the only query is past=true or past=false")
        found = self._trips.list_trips(include_past=past == ["true"])
        return Reply(200, {"trips": [views.summary(item) for item in found]})

    def _show_trip(self, request: Request) -> Reply:
        caller = request.member()
        return Reply(200, views.detail(self._trips.detail(caller, request.ids[0]), caller))

    def _sign_up(self, request: Request) -> Reply:
        request.only("member_id", "guest_name")
        guest: str | None | Unchanged = Unchanged.GUEST
        if "guest_name" in request.body:
            raw = request.body["guest_name"]
            guest = None if raw is None else validate.text(raw, "guest_name", 100)
        result = self._trips.sign_up(
            request.member(), request.ids[0], request.named_member_id(), guest
        )
        return Reply(200, views.standing(result))

    def _accept(self, request: Request) -> Reply:
        request.only("member_id")
        result = self._trips.accept(request.member(), request.ids[0], request.named_member_id())
        return Reply(200, views.standing(result))

    def _drop_out(self, request: Request) -> Reply:
        request.only("member_id")
        self._trips.drop_out(request.member(), request.ids[0], request.named_member_id())
        return Reply(200, {})


def _json_object(raw: bytes) -> dict[str, object]:
    """The JSON object in a body, or {} for none. Raises Refused (INVALID)."""
    if not raw:
        return {}
    try:
        parsed: object = json.loads(raw)
    except (ValueError, RecursionError) as error:
        raise validate.invalid("the body is not valid JSON") from error
    if not isinstance(parsed, dict):
        raise validate.invalid("the body must be a JSON object")
    return {str(key): value for key, value in parsed.items()}


class Server(ThreadingHTTPServer):
    """Listens on 127.0.0.1, serving a bounded number of connections at once."""

    daemon_threads = True
    request_queue_size = _MOST_CONNECTIONS

    def __init__(self, port: int, api: Api, outbox: Outbox) -> None:
        """Raises OSError if the port cannot be bound."""
        self.api = api
        self.outbox = outbox
        self._slots = threading.BoundedSemaphore(_MOST_CONNECTIONS)
        super().__init__(("127.0.0.1", port), RequestHandler)

    def process_request(
        self, request: socket.socket | tuple[bytes, socket.socket], client_address: object
    ) -> None:
        self._slots.acquire()
        try:
            super().process_request(request, client_address)
        except RuntimeError:
            # No thread could be started, so nothing else will free the slot.
            self._slots.release()
            raise

    def process_request_thread(
        self, request: socket.socket | tuple[bytes, socket.socket], client_address: object
    ) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()


class RequestHandler(BaseHTTPRequestHandler):
    server: Server
    timeout = 10

    def do_GET(self) -> None:
        self._serve()

    def do_POST(self) -> None:
        self._serve()

    def do_PATCH(self) -> None:
        self._serve()

    def do_DELETE(self) -> None:
        self._serve()

    def _serve(self) -> None:
        request_id = secrets.token_hex(6)
        try:
            reply = self._dispatch()
        except Refused as refusal:
            reply = Reply(_STATUS[refusal.reason], {"error": refusal.message})
        except (sqlite3.Error, ClockError, OSError):
            _log.exception("request %s failed: %s %s", request_id, self.command, self._path())
            reply = Reply(500, {"error": "something went wrong", "request_id": request_id})
        else:
            self._deliver_mail(request_id)
        _log.info("request %s: %s %s %d", request_id, self.command, self._path(), reply.status)
        self._send(reply)

    def _path(self) -> str:
        """The path without its query, safe to log."""
        return self.path.split("?", 1)[0][:200].encode("unicode_escape").decode("ascii")

    def _deliver_mail(self, request_id: str) -> None:
        try:
            self.server.outbox.deliver()
        except (sqlite3.Error, OSError):
            # The change is saved and its mail stays queued; the scheduler retries it.
            _log.exception("request %s: mail delivery deferred", request_id)

    def _dispatch(self) -> Reply:
        try:
            url = urlsplit(self.path)
            query = parse_qs(url.query, keep_blank_values=True, max_num_fields=5)
        except ValueError as error:
            raise validate.invalid("the address is not valid") from error
        # Read before any refusal: closing with unread data can lose the reply.
        raw = self._read_body()
        path_known = False
        for route in self.server.api.routes:
            match = route.path.fullmatch(url.path)
            if match is None:
                continue
            path_known = True
            if route.method != self.command:
                continue
            caller = self.server.api.authorise(
                route.access, self.headers.get("Authorization", "")
            )
            request = Request(
                body=_json_object(raw),
                query=query,
                ids=[int(group) for group in match.groups()],
                idempotency_key=self.headers.get("Idempotency-Key"),
                caller=caller,
            )
            return route.handler(request)
        if path_known:
            return Reply(405, {"error": "method not allowed"})
        raise Refused(Reason.NOT_FOUND, "no such address")

    def _read_body(self) -> bytes:
        """The body sent, within the size limit. Raises Refused (INVALID)."""
        if self.headers.get("Transfer-Encoding") is not None:
            raise validate.invalid("send a Content-Length, not a chunked body")
        declared = self.headers.get("Content-Length", "0")
        if not (declared.isascii() and declared.isdigit() and len(declared) <= 6):
            raise validate.invalid("Content-Length is not valid")
        if int(declared) > _LARGEST_BODY:
            raise validate.invalid("the body is too large")
        return self.rfile.read(int(declared))

    def _send(self, reply: Reply) -> None:
        payload = json.dumps(reply.body).encode("utf-8")
        self.send_response(reply.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    # The signature is the base class's; its message and explanation could echo input.
    def send_error(
        self,
        code: int,
        message: str | None = None,  # noqa: ARG002
        explain: str | None = None,  # noqa: ARG002
    ) -> None:
        """JSON for the errors the standard library raises itself, such as a bad method."""
        self._send(Reply(code, {"error": self.responses.get(code, ("error", ""))[0]}))

    def log_message(self, format: str, *args: object) -> None:
        """Silenced: its lines could carry query strings. `_serve` logs each request."""
