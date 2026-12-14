"""The HTTP interface: routing, who may call what, and JSON in and out."""
from __future__ import annotations

import json
import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler
from typing import Any
from urllib.parse import SplitResult, parse_qs, urlsplit

from . import auth, bookings, fields, history, limits, logs, mail, members, trips
from .context import App, Work
from .errors import ClockError, Refused
from .models import Access, Member

LOGIN_REQUEST_PATH = "/login/request"


@dataclass
class Request:
    body: dict[str, Any]
    query: dict[str, list[str]]
    ids: list[int]
    session: str = ""
    member: Member | None = None

    @property
    def caller(self) -> Member:
        """The logged-in member. Only for routes that require one."""
        if self.member is None:
            raise Refused(401, "Please log in.")
        return self.member


Response = tuple[int, dict[str, Any]]
View = Callable[[Work, Request], Response]


def request_link(work: Work, request: Request) -> Response:
    auth.request_link(work, request.body)
    return 200, {}


def log_in(work: Work, request: Request) -> Response:
    return 200, auth.log_in(work, request.body)


def log_out(work: Work, request: Request) -> Response:
    auth.log_out(work, request.caller, request.session,
                 fields.flag(request.body, "everywhere"))
    return 200, {}


def me(work: Work, request: Request) -> Response:
    return 200, members.view(request.caller)


def _wanted(request: Request, key: str) -> bool:
    """?key, ?key=1 and ?key=true switch something on."""
    return request.query.get(key, ["no"])[0].lower() in ("", "1", "true", "yes")


def list_members(work: Work, request: Request) -> Response:
    return 200, {"members": members.listing(work, _wanted(request, "include_removed"))}


def add_member(work: Work, request: Request) -> Response:
    return 201, {"id": members.add(work, request.caller, request.body)}


def update_member(work: Work, request: Request) -> Response:
    members.update(work, request.caller, request.ids[0], request.body)
    return 200, {}


def remove_member(work: Work, request: Request) -> Response:
    members.remove(work, request.caller, request.ids[0])
    return 200, {}


def list_trips(work: Work, request: Request) -> Response:
    include_past = _wanted(request, "include_past")
    return 200, {"trips": trips.listing(work, request.caller, include_past)}


def show_trip(work: Work, request: Request) -> Response:
    return 200, trips.detail(work, request.caller, request.ids[0])


def create_trip(work: Work, request: Request) -> Response:
    return 201, {"id": trips.create(work, request.caller, request.body)}


def update_trip(work: Work, request: Request) -> Response:
    trips.update(work, request.caller, request.ids[0], request.body)
    return 200, {}


def cancel_trip(work: Work, request: Request) -> Response:
    trips.cancel(work, request.caller, request.ids[0], request.body)
    return 200, {}


def reopen_trip(work: Work, request: Request) -> Response:
    trips.reopen(work, request.caller, request.ids[0])
    return 200, {}


def _subject(work: Work, request: Request) -> Member:
    """Who a booking call is about: the caller, or whoever an organiser names."""
    caller = request.caller
    member_id = request.body.get("member_id")
    if member_id is None or member_id == caller.id:
        return caller
    if not caller.organiser:
        raise Refused(403, "Only an organiser can act for another member.")
    if type(member_id) is not int or not 0 < member_id < limits.ID_MAX:
        raise Refused(400, "'member_id' must be a number.")
    return members.get(work, member_id)


def _guest_name(request: Request, key: str, required: bool = False) -> str:
    return fields.text(request.body, key, limits.GUEST_NAME_MAX, required)


def sign_up(work: Work, request: Request) -> Response:
    guest = _guest_name(request, "guest_name")
    return 200, bookings.sign_up(work, request.caller, _subject(work, request),
                                 trips.get(work, request.ids[0]), guest)


def rename_guest(work: Work, request: Request) -> Response:
    new_name = _guest_name(request, "guest_name", required=True)
    old_name = _guest_name(request, "replaces")
    return 200, bookings.rename_guest(work, request.caller, _subject(work, request),
                                      trips.get(work, request.ids[0]), new_name, old_name)


def drop_out(work: Work, request: Request) -> Response:
    bookings.drop_out(work, request.caller, _subject(work, request),
                      trips.get(work, request.ids[0]),
                      fields.flag(request.body, "guest_only"))
    return 200, {}


def accept(work: Work, request: Request) -> Response:
    return 200, bookings.accept(work, request.caller, _subject(work, request),
                                trips.get(work, request.ids[0]),
                                fields.flag(request.body, "without_guest"))


def show_log(work: Work, request: Request) -> Response:
    def number(key: str) -> int | None:
        value = request.query.get(key, [""])[0]
        if not value:
            return None
        if not re.fullmatch(ID, value):
            raise Refused(400, f"'{key}' must be a number.")
        return int(value)

    return 200, {"log": history.entries(work, number("trip_id"), number("member_id"))}


def mail_failures(work: Work, request: Request) -> Response:
    return 200, {"failures": mail.failures(work)}


def resend_mail(work: Work, request: Request) -> Response:
    mail.resend(work, request.caller, request.ids[0])
    return 200, {}


def warnings(work: Work, request: Request) -> Response:
    """What an organiser's screen should draw attention to."""
    found = []
    if work.app.settings.problem:
        found.append("The settings file has a mistake, so the previous settings are in "
                     f"use: {work.app.settings.problem}")
    failed = len(work.db.failed_mail())
    if failed:
        found.append(f"Emails that have not gone out: {failed}.")
    return 200, {"warnings": found}


ID = r"(\d{1,12})"


@dataclass(frozen=True)
class Route:
    method: str
    pattern: str
    access: Access
    view: View


ROUTES = [
    Route("POST", LOGIN_REQUEST_PATH, Access.ANYONE, request_link),
    Route("POST", "/login", Access.ANYONE, log_in),
    Route("POST", "/logout", Access.MEMBER, log_out),
    Route("GET", "/me", Access.MEMBER, me),
    Route("GET", "/members", Access.ORGANISER, list_members),
    Route("POST", "/members", Access.ORGANISER, add_member),
    Route("PATCH", f"/members/{ID}", Access.MEMBER, update_member),
    Route("DELETE", f"/members/{ID}", Access.ORGANISER, remove_member),
    Route("GET", "/trips", Access.MEMBER, list_trips),
    Route("POST", "/trips", Access.ORGANISER, create_trip),
    Route("GET", f"/trips/{ID}", Access.MEMBER, show_trip),
    Route("PATCH", f"/trips/{ID}", Access.ORGANISER, update_trip),
    Route("POST", f"/trips/{ID}/cancel", Access.ORGANISER, cancel_trip),
    Route("POST", f"/trips/{ID}/reopen", Access.ORGANISER, reopen_trip),
    Route("POST", f"/trips/{ID}/signup", Access.MEMBER, sign_up),
    Route("POST", f"/trips/{ID}/guest", Access.MEMBER, rename_guest),
    Route("POST", f"/trips/{ID}/dropout", Access.MEMBER, drop_out),
    Route("POST", f"/trips/{ID}/accept", Access.MEMBER, accept),
    Route("GET", "/log", Access.ORGANISER, show_log),
    Route("GET", "/mail/failures", Access.ORGANISER, mail_failures),
    Route("POST", f"/mail/failures/{ID}/resend", Access.ORGANISER, resend_mail),
    Route("GET", "/warnings", Access.ORGANISER, warnings),
]


def make_handler(app: App, mailer: mail.Mailer) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        timeout = limits.SOCKET_TIMEOUT_SECONDS

        def do_GET(self) -> None:
            self._handle()

        do_POST = do_PATCH = do_PUT = do_DELETE = do_GET

        def _handle(self) -> None:
            started = time.monotonic()
            logs.new_request_id()
            url = urlsplit(self.path)
            try:
                status, reply = self._dispatch(url)
            except Refused as refusal:
                status, reply = refusal.status, {"error": refusal.message}
            except ClockError:
                logging.exception("no time for %s %s", self.command, url.path)
                status, reply = 503, {"error": "Please try again in a moment."}
            except Exception:  # the outermost boundary: report it and keep serving
                logging.exception("error handling %s %s", self.command, url.path)
                status, reply = 500, {"error": "Something went wrong. Please try again."}
            if url.path.rstrip("/") == LOGIN_REQUEST_PATH:
                spent = time.monotonic() - started
                time.sleep(max(0.0, limits.LOGIN_REPLY_SECONDS - spent))
            self._reply(status, reply)

        def _dispatch(self, url: SplitResult) -> Response:
            path = url.path.rstrip("/")
            if path == "/health" and self.command == "GET":
                return 200, {"status": "ok"}
            matches = [(route, match) for route in ROUTES
                       if (match := re.fullmatch(route.pattern, path))]
            if not matches:
                raise Refused(404, "Not found.")
            chosen = next((pair for pair in matches if pair[0].method == self.command), None)
            if chosen is None:
                raise Refused(405, "That method is not allowed here.")
            route, match = chosen

            request = Request(body=self._body(), ids=[int(g) for g in match.groups()],
                              query=parse_qs(url.query, keep_blank_values=True))
            with app.work() as work:
                if route.access is not Access.ANYONE:
                    scheme, _, token = self.headers.get("Authorization", "").partition(" ")
                    request.session = token.strip() if scheme.lower() == "bearer" else ""
                    request.member = auth.member_for(work, request.session)
                    if route.access is Access.ORGANISER and not request.member.organiser:
                        raise Refused(403, "Only an organiser can do that.")
                response = route.view(work, request)
            if path == LOGIN_REQUEST_PATH:
                mailer.wake()  # waiting would show whether there was anything to send
            elif self.command != "GET":
                mailer.flush()
            return response

        def _body(self) -> dict[str, Any]:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise Refused(400, "Bad Content-Length.") from None
            if length < 0 or length > limits.BODY_MAX_BYTES:
                raise Refused(413, "The request is too large.")
            raw = self.rfile.read(length)
            if not raw.strip():
                return {}
            try:
                body = json.loads(raw)
                json.dumps(body, ensure_ascii=False).encode()  # rejects lone surrogates
            except (ValueError, RecursionError):
                raise Refused(400, "The request body is not valid JSON.") from None
            if not isinstance(body, dict):
                raise Refused(400, "The request body must be a JSON object.")
            return body

        def _reply(self, status: int, reply: dict[str, Any]) -> None:
            request_id = logs.request_id.get()
            if status >= 400:
                reply = dict(reply, request_id=request_id)
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Request-ID", request_id)
            self.end_headers()
            self.wfile.write(data)

        def send_error(self, code: int, message: str | None = None,
                       explain: str | None = None) -> None:
            """Errors the base class raises itself are JSON too."""
            logs.new_request_id()
            self._reply(code, {"error": message or "Bad request."})

        def log_message(self, format: str, *args: Any) -> None:
            logging.info(format, *args)

    return Handler
