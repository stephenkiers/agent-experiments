"""JSON over HTTP: routing, permissions, and turning errors into statuses."""
from __future__ import annotations

import json
import logging
import os
import re
import secrets
import socket
import sqlite3
import sys
import threading
import time
import urllib.parse
from collections.abc import Callable
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from . import auth, bookings, history, inputs, mail, members, reminders, settings, trips
from .app import App
from .context import Context
from .errors import (
    ClockError,
    ConfigError,
    Conflict,
    InvalidInput,
    NotAllowed,
    NotFound,
    NotLoggedIn,
    Refused,
)
from .limits import (
    FAILURES_PAGE,
    LISTEN_BACKLOG,
    LOG_PAGE,
    MAX_BODY_BYTES,
    MAX_CONCURRENT_REQUESTS,
    MAX_ID,
    MEMBERS_PAGE,
    REQUEST_ID_BYTES,
    REQUEST_TIMEOUT_SECONDS,
    TRIPS_PAGE,
)
from .models import Member, Role

log = logging.getLogger(__name__)

STATUS: dict[type[Refused], int] = {
    InvalidInput: 400, NotLoggedIn: 401, NotAllowed: 403, NotFound: 404, Conflict: 409,
}

Reply = dict[str, object]


class HttpRefused(Exception):
    """A refusal that is about HTTP itself."""

    def __init__(self, message: str, status: int) -> None:
        super().__init__(message)
        self.message = message
        self.status = status


@dataclass
class Request:
    body: inputs.Body
    query: dict[str, str]
    session: str
    resource_id: int  # the {id} in the path, or 0
    member: Member | None = None

    @property
    def actor(self) -> Member:
        """The logged-in member; only for routes that require one."""
        assert self.member is not None
        return self.member


Handle = Callable[[Context, Request], Reply]


@dataclass(frozen=True)
class Route:
    method: str
    path: re.Pattern[str]
    role: Role
    status: int
    handle: Handle


ROUTES: list[Route] = []


def route(method: str, path: str, role: Role, status: int = 200) -> Callable[[Handle], Handle]:
    def register(handle: Handle) -> Handle:
        pattern = re.compile("^" + path.replace("{id}", r"([0-9]{1,15})") + "$")
        ROUTES.append(Route(method, pattern, role, status, handle))
        return handle
    return register


# ---- the routes


@route("GET", "/health", Role.ANYONE)
def health(ctx: Context, request: Request) -> Reply:
    return {"ok": True}


@route("POST", "/login/request", Role.ANYONE)
def login_request(ctx: Context, request: Request) -> Reply:
    auth.request_link(ctx, inputs.LinkRequest.parse(request.body))
    return {}


@route("POST", "/login", Role.ANYONE)
def login(ctx: Context, request: Request) -> Reply:
    return auth.log_in(ctx, inputs.LogIn.parse(request.body))


@route("POST", "/logout", Role.MEMBER)
def logout(ctx: Context, request: Request) -> Reply:
    auth.log_out(ctx, request.actor, request.session, inputs.LogOut.parse(request.body))
    return {}


@route("GET", "/members", Role.ORGANISER)
def list_members(ctx: Context, request: Request) -> Reply:
    return members.listing(ctx, inputs.page(request.query, MEMBERS_PAGE))


@route("POST", "/members", Role.ORGANISER, 201)
def add_member(ctx: Context, request: Request) -> Reply:
    return {"id": members.add(ctx, request.actor, inputs.NewMember.parse(request.body))}


@route("PATCH", "/members/{id}", Role.MEMBER)
def change_member(ctx: Context, request: Request) -> Reply:
    # Checked before the lookup, so members cannot probe which ids exist.
    if not request.actor.organiser and request.resource_id != request.actor.id:
        raise NotAllowed("Only an organiser can change another member.")
    members.update(ctx, request.actor, ctx.current_member(request.resource_id),
                   inputs.MemberChanges.parse(request.body))
    return {}


@route("GET", "/members/{id}/removal", Role.ORGANISER)
def preview_removal(ctx: Context, request: Request) -> Reply:
    """For screens to show before asking "are you sure?"."""
    member = ctx.current_member(request.resource_id)
    return {"bookings": members.removal_effects(ctx, member)}


@route("DELETE", "/members/{id}", Role.ORGANISER)
def remove_member(ctx: Context, request: Request) -> Reply:
    inputs.no_fields(request.body)
    member = ctx.current_member(request.resource_id)
    return {"removed_bookings": members.remove(ctx, request.actor, member)}


@route("GET", "/trips", Role.MEMBER)
def list_trips(ctx: Context, request: Request) -> Reply:
    page = inputs.page(request.query, TRIPS_PAGE, "past")
    past = request.query.get("past", "0")
    if past not in ("0", "1", "true", "false"):
        raise InvalidInput("past must be true or false")
    return trips.listing(ctx, request.actor, past in ("1", "true"), page)


@route("POST", "/trips", Role.ORGANISER, 201)
def create_trip(ctx: Context, request: Request) -> Reply:
    return {"id": trips.create(ctx, request.actor, inputs.NewTrip.parse(request.body))}


@route("GET", "/trips/{id}", Role.MEMBER)
def show_trip(ctx: Context, request: Request) -> Reply:
    return trips.view(ctx, request.actor, trips.get(ctx, request.resource_id))


@route("PATCH", "/trips/{id}", Role.ORGANISER)
def change_trip(ctx: Context, request: Request) -> Reply:
    trips.update(ctx, request.actor, trips.get(ctx, request.resource_id),
                 inputs.TripChanges.parse(request.body))
    return {}


@route("POST", "/trips/{id}/cancel", Role.ORGANISER)
def cancel_trip(ctx: Context, request: Request) -> Reply:
    trips.cancel(ctx, request.actor, trips.get(ctx, request.resource_id),
                 inputs.Cancellation.parse(request.body))
    return {}


@route("POST", "/trips/{id}/signup", Role.MEMBER)
def signup(ctx: Context, request: Request) -> Reply:
    return bookings.sign_up(ctx, request.actor, trips.get(ctx, request.resource_id),
                            inputs.SignUp.parse(request.body))


@route("POST", "/trips/{id}/dropout", Role.MEMBER)
def dropout(ctx: Context, request: Request) -> Reply:
    bookings.drop_out(ctx, request.actor, trips.get(ctx, request.resource_id),
                      inputs.DropOut.parse(request.body))
    return {}


@route("POST", "/trips/{id}/accept", Role.MEMBER)
def accept(ctx: Context, request: Request) -> Reply:
    return bookings.accept(ctx, request.actor, trips.get(ctx, request.resource_id),
                           inputs.Accept.parse(request.body))


@route("GET", "/log", Role.ORGANISER)
def read_log(ctx: Context, request: Request) -> Reply:
    query = request.query
    inputs.check_query(query, "limit", "before", "trip_id", "member_id")

    def wanted(key: str) -> int | None:
        return inputs.query_number(query, key, 0, 1, MAX_ID) if key in query else None

    default, largest = LOG_PAGE
    return history.entries(
        ctx, inputs.query_number(query, "limit", default, 1, largest),
        inputs.query_number(query, "before", MAX_ID, 1, MAX_ID),
        wanted("trip_id"), wanted("member_id"))


@route("GET", "/mail/failures", Role.ORGANISER)
def mail_failures(ctx: Context, request: Request) -> Reply:
    return mail.failures(ctx, inputs.page(request.query, FAILURES_PAGE))


@route("POST", "/mail/failures/{id}/retry", Role.ORGANISER)
def retry_mail(ctx: Context, request: Request) -> Reply:
    inputs.no_fields(request.body)
    mail.retry(ctx, request.resource_id)
    return {}


@route("POST", "/mail/failures/{id}/dismiss", Role.ORGANISER)
def dismiss_mail(ctx: Context, request: Request) -> Reply:
    inputs.no_fields(request.body)
    mail.dismiss(ctx, request.resource_id)
    return {}


# ---- the steps of handling a request


def find_route(method: str, path: str) -> tuple[Route, int]:
    """The route and the id in the path. Raises HttpRefused (404 or 405)."""
    found = [(r, match) for r in ROUTES if (match := r.path.match(path))]
    if not found:
        raise HttpRefused("There is nothing at that address.", 404)
    for candidate, match in found:
        if candidate.method == method:
            return candidate, int(match.group(1)) if match.groups() else 0
    raise HttpRefused("That method is not allowed here.", 405)


def parse_body(raw: bytes) -> dict[str, object]:
    """Raises InvalidInput unless it is empty or a sound JSON object."""
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        raise InvalidInput("The body is not valid JSON.") from None
    if not isinstance(data, dict):
        raise InvalidInput("The body must be a JSON object.")
    try:  # JSON can carry half-characters that cannot be stored
        json.dumps(data, ensure_ascii=False).encode("utf-8")
    except (UnicodeError, RecursionError):
        raise InvalidInput("The body contains invalid characters.") from None
    return data


def authorise(ctx: Context, role: Role, session: str) -> Member | None:
    """Raises NotLoggedIn or NotAllowed."""
    if role == Role.ANYONE:
        return None
    member = auth.member_for(ctx, session)
    if role == Role.ORGANISER and not member.organiser:
        raise NotAllowed("Only an organiser can do that.")
    return member


def run_route(app: App, chosen: Route, request: Request) -> Reply:
    """The whole call is one transaction."""
    with app.transaction() as ctx:
        request.member = authorise(ctx, chosen.role, request.session)
        reply = chosen.handle(ctx, request)
        if chosen.method != "GET":
            reminders.queue_due(ctx)  # someone may just have got a late place
    return reply


def send_mail(app: App, request_id: str) -> None:
    """The change is already saved, so trouble here must not fail the request.
    The mail stays queued and the timer tries again."""
    try:
        app.send_soon()
    except (sqlite3.Error, OSError, ClockError):
        log.exception("request=%s could not deliver mail yet", request_id)


class Handler(BaseHTTPRequestHandler):
    timeout = REQUEST_TIMEOUT_SECONDS
    server: Any  # anything with an `app`
    _current: Request | None = None  # kept so refusals can be logged with the member

    def _read_body(self) -> bytes:
        length = self.headers.get("Content-Length") or "0"
        if not (length.isascii() and length.isdigit() and len(length) < 10
                and int(length) <= MAX_BODY_BYTES):
            raise HttpRefused("The body is too large or its length is wrong.", 413)
        return self.rfile.read(int(length))

    def _session(self) -> str:
        scheme, _, session = (self.headers.get("Authorization") or "").partition(" ")
        return session.strip() if scheme.lower() == "bearer" else ""

    def _respond(self, request_id: str) -> tuple[int, Reply]:
        app: App = self.server.app
        url = urllib.parse.urlsplit(self.path)
        raw = self._read_body()
        chosen, resource_id = find_route(self.command, url.path)
        if chosen.handle is health and app.failed:
            raise HttpRefused(app.failed, 503)
        body = {} if self.command == "GET" else parse_body(raw)
        query = dict(urllib.parse.parse_qsl(url.query, keep_blank_values=True))
        request = self._current = Request(body, query, self._session(), resource_id)
        reply = run_route(app, chosen, request)
        if chosen.method != "GET":
            send_mail(app, request_id)
        return chosen.status, reply

    def _serve(self) -> None:
        request_id = secrets.token_hex(REQUEST_ID_BYTES)
        started = time.monotonic()
        path = urllib.parse.urlsplit(self.path).path
        self._current = None
        reason = ""
        try:
            status, reply = self._respond(request_id)
        except Refused as refusal:
            status, reason = STATUS[type(refusal)], refusal.message
        except HttpRefused as refusal:
            status, reason = refusal.status, refusal.message
        except (ClockError, ConfigError) as error:
            log.error("request=%s %s", request_id, error)
            status, reason = 503, "The service is not set up correctly. Please try later."
        except Exception:  # last resort: report it, with something to quote
            log.exception("request=%s failed: %s %s", request_id, self.command, path)
            status, reason = 500, "Something went wrong."
        if reason:
            reply = {"error": reason, "request_id": request_id}
        member = self._current.member if self._current else None
        trip = re.match(r"/trips/([0-9]+)", path)
        log.log(
            logging.DEBUG if path == "/health" and status == 200 else logging.INFO,
            "request=%s %s %s status=%s member=%s trip=%s ms=%d%s",
            request_id, self.command, path, status, member.id if member else "-",
            trip.group(1) if trip else "-", (time.monotonic() - started) * 1000,
            f" refused={reason!r}" if reason else "")
        self._write(status, reply, request_id)

    def _write(self, status: int, reply: Reply, request_id: str) -> None:
        payload = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Request-Id", request_id)
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _serve

    def log_message(self, format: str, *args: object) -> None:
        # _serve logs every request; this is left for the library's own errors.
        log.debug(format, *args)


class Server(ThreadingHTTPServer):
    """Serves at most MAX_CONCURRENT_REQUESTS at once; others wait their turn."""

    daemon_threads = True
    request_queue_size = LISTEN_BACKLOG

    def __init__(self, port: int, app: App) -> None:
        super().__init__(("127.0.0.1", port), Handler)
        self.app = app
        self._slots = threading.BoundedSemaphore(MAX_CONCURRENT_REQUESTS)

    def process_request(self, request: socket.socket | tuple[bytes, socket.socket],
                        client_address: Any) -> None:
        self._slots.acquire()
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._slots.release()
            raise

    def process_request_thread(self, request: socket.socket | tuple[bytes, socket.socket],
                               client_address: Any) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        chosen = settings.read(os.environ)
        app = App(chosen.data_dir, chosen.organiser_email, chosen.mail_sender)
        server = Server(chosen.port, app)
    except (ValueError, OSError, sqlite3.Error, ImportError, AttributeError,
            ClockError, ConfigError) as error:
        sys.exit(f"Could not start: {error}")
    app.start_timers()
    log.info("listening on http://127.0.0.1:%s", server.server_port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.stop()
        server.server_close()
