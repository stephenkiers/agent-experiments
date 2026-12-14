"""The HTTP side: routing, JSON in and out, and the timer for timed work.

Handlers only parse the request, call one domain function and shape the reply.
"""

from __future__ import annotations

import json
import logging
import os
import re
import secrets
import sqlite3
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, List, Mapping, Optional, Pattern, Tuple, cast
from urllib.parse import parse_qs, urlsplit

from . import alerts, auth, bookings, history, limits, logs, mail, members, reminders, trips, views
from .clock import Clock
from .config import ConfigFile
from .context import App, Work
from .db import Database
from .errors import ClockError, ClubError, ConfigError, Refused, bad_request, forbidden, not_found
from .models import Audience, Json, Member
from .requests import (
    AcceptRequest,
    CancelRequest,
    DropoutRequest,
    LinkRequest,
    LoginRequest,
    LogoutRequest,
    MemberChanges,
    NewMember,
    NewTrip,
    SignupRequest,
    TripChanges,
)
from .settings import Settings

log = logging.getLogger("club")

Reply = Tuple[int, Json]
OK: Reply = (200, {"ok": True})


@dataclass(frozen=True)
class Request:
    work: Work
    user: Optional[Member]  # None only where anyone may call
    body: Mapping[str, object]
    query: Dict[str, List[str]]
    authorization: str
    path_id: int  # the number in the address, or 0

    @property
    def member(self) -> Member:
        assert self.user is not None, "only for addresses that need a login"
        return self.user

    def number(self, name: str, default: int, low: int = 0, high: int = limits.MAX_ID) -> int:
        """A whole number from the query string. Raises Refused 400."""
        value = self.query.get(name, [None])[0]
        if value is None:
            return default
        if not re.fullmatch(r"[0-9]{1,18}", value) or not low <= int(value) <= high:
            raise bad_request(f"{name} must be a number from {low} to {high}.")
        return int(value)

    def optional_number(self, name: str) -> Optional[int]:
        return self.number(name, 0) if name in self.query else None


Handle = Callable[[Request], Reply]


@dataclass(frozen=True)
class Route:
    method: str
    pattern: Pattern[str]
    audience: Audience
    handle: Handle


ROUTES: List[Route] = []


def route(method: str, path: str, audience: Audience = Audience.MEMBER) -> Callable[[Handle], Handle]:
    """Register a handler. "{trip}" or "{member}" in `path` stands for that id."""
    pattern = re.compile(re.sub(r"\{(\w+)\}", r"(?P<\1>[0-9]{1,18})", path) + "$")

    def register(handle: Handle) -> Handle:
        ROUTES.append(Route(method, pattern, audience, handle))
        return handle

    return register


@route("GET", "/health", Audience.ANYONE)
def health(req: Request) -> Reply:
    return OK


@route("POST", "/login/request", Audience.ANYONE)
def login_request(req: Request) -> Reply:
    auth.request_link(req.work, LinkRequest.parse(req.body))
    return 200, {"ok": True, "message": "If that address belongs to a member, a login link is on its way."}


@route("POST", "/login", Audience.ANYONE)
def login(req: Request) -> Reply:
    return 200, auth.log_in(req.work, LoginRequest.parse(req.body))


@route("POST", "/logout")
def logout(req: Request) -> Reply:
    auth.log_out(req.work, req.member, req.authorization, LogoutRequest.parse(req.body))
    return OK


@route("GET", "/members", Audience.ORGANISER)
def list_members(req: Request) -> Reply:
    limit = req.number("limit", limits.MEMBERS_PAGE, 1, limits.MEMBERS_PAGE)
    return 200, views.member_page(req.work, limit, req.number("offset", 0))


@route("POST", "/members", Audience.ORGANISER)
def add_member(req: Request) -> Reply:
    return 201, {"id": members.add(req.work, req.member, NewMember.parse(req.body))}


@route("PATCH", "/members/{member}")
def change_member(req: Request) -> Reply:
    members.update(req.work, req.member, req.path_id, MemberChanges.parse(req.body))
    return OK


@route("DELETE", "/members/{member}", Audience.ORGANISER)
def remove_member(req: Request) -> Reply:
    members.remove(req.work, req.member, req.path_id)
    return OK


@route("POST", "/trips", Audience.ORGANISER)
def create_trip(req: Request) -> Reply:
    new = NewTrip.parse(req.body, req.work.config.zone)
    return 201, {"id": trips.create(req.work, req.member, new)}


@route("PATCH", "/trips/{trip}", Audience.ORGANISER)
def change_trip(req: Request) -> Reply:
    changes = TripChanges.parse(req.body, req.work.config.zone)
    trips.update(req.work, req.member, req.path_id, changes)
    return OK


@route("POST", "/trips/{trip}/cancel", Audience.ORGANISER)
def cancel_trip(req: Request) -> Reply:
    trips.cancel(req.work, req.member, req.path_id, CancelRequest.parse(req.body))
    return OK


@route("GET", "/trips")
def list_trips(req: Request) -> Reply:
    include_past = req.query.get("past", [""])[0].lower() in ("1", "true", "yes")
    limit = req.number("limit", limits.TRIPS_PAGE, 1, limits.TRIPS_PAGE)
    return 200, views.trip_page(req.work, include_past=include_past, limit=limit,
                                offset=req.number("offset", 0))


@route("GET", "/trips/{trip}")
def show_trip(req: Request) -> Reply:
    return 200, views.trip_detail(req.work, req.member, req.path_id)


def _note_member(member_id: Optional[int]) -> None:
    if member_id is not None:
        logs.concerns("member", member_id)


@route("POST", "/trips/{trip}/signup")
def signup(req: Request) -> Reply:
    wanted = SignupRequest.parse(req.body)
    _note_member(wanted.member_id)
    booking = bookings.sign_up(req.work, req.member, req.path_id, wanted)
    return 200, bookings.status_reply(req.work.store, booking)


@route("POST", "/trips/{trip}/dropout")
def dropout(req: Request) -> Reply:
    wanted = DropoutRequest.parse(req.body)
    _note_member(wanted.member_id)
    bookings.drop_out(req.work, req.member, req.path_id, wanted)
    return OK


@route("POST", "/trips/{trip}/accept")
def accept(req: Request) -> Reply:
    wanted = AcceptRequest.parse(req.body)
    _note_member(wanted.member_id)
    booking = bookings.accept(req.work, req.member, req.path_id, wanted)
    return 200, bookings.status_reply(req.work.store, booking)


@route("GET", "/log", Audience.ORGANISER)
def read_log(req: Request) -> Reply:
    return 200, history.page(
        req.work,
        trip_id=req.optional_number("trip_id"),
        member_id=req.optional_number("member_id"),
        before=req.optional_number("before"),
        limit=req.number("limit", limits.HISTORY_PAGE, 1, limits.HISTORY_PAGE),
    )


@route("GET", "/mail/failures", Audience.ORGANISER)
def mail_failures(req: Request) -> Reply:
    limit = req.number("limit", limits.FAILURES_PAGE, 1, limits.FAILURES_PAGE)
    return 200, mail.failures(req.work.store, limit, req.number("offset", 0))


def queue_timed_mail(app: App) -> None:
    """Queue whatever has become due. Raises ClockError, ConfigError or sqlite3.Error."""
    with app.work() as work:
        reminders.send_due(work)
        alerts.send_due(work)


class Handler(BaseHTTPRequestHandler):
    server_version = "WalkingClub/1.0"
    timeout = limits.REQUEST_TIMEOUT_SECONDS

    @property
    def app(self) -> App:
        return cast("Server", self.server).app

    def _handle(self) -> None:
        request_id = secrets.token_hex(limits.REQUEST_ID_BYTES)
        with logs.tagged(request_id):
            try:
                status, body = self._dispatch()
            except Refused as refusal:
                log.info("Refused: %s", refusal.message)
                status, body = refusal.status, {"error": refusal.message, "request_id": request_id}
            except (ClockError, ConfigError) as problem:
                log.error("%s", problem)
                message = "The server's settings need attention. Please tell an organiser."
                status, body = 503, {"error": message, "request_id": request_id}
            except Exception:  # the last resort, so the caller always gets an answer
                log.exception("Error handling %s %s", self.command, urlsplit(self.path).path)
                status, body = 500, {"error": "Something went wrong.", "request_id": request_id}
            else:
                if self.command != "GET":
                    self._after_change()
            self._reply(status, body)

    def _after_change(self) -> None:
        """Send what the change has caused before replying. The change is already saved,
        so a database, file or settings problem is only logged; the timer tries again."""
        try:
            queue_timed_mail(self.app)
            if self.app.mailer.sender.immediate:
                self.app.mailer.deliver_due()
        except (ClubError, sqlite3.Error, OSError):
            log.exception("The change was saved, but its mail could not be sent yet")

    def _dispatch(self) -> Reply:
        url = urlsplit(self.path)
        path = url.path.rstrip("/") or "/"
        data = self._read_body()
        allowed_other_method = False
        for candidate in ROUTES:
            match = candidate.pattern.match(path)
            if not match:
                continue
            if candidate.method != self.command:
                allowed_other_method = True
                continue
            ids = {kind: int(number) for kind, number in match.groupdict().items()}
            for kind, number in ids.items():
                logs.concerns(kind, number)
            return self._call(candidate, data, parse_qs(url.query), next(iter(ids.values()), 0))
        if allowed_other_method:
            raise Refused(405, "That can't be done with this address.")
        raise not_found("No such address.")

    def _call(self, chosen: Route, data: Mapping[str, object], query: Dict[str, List[str]],
              path_id: int) -> Reply:
        authorization = self.headers.get("Authorization") or ""
        with self.app.work() as work:
            user = None
            if chosen.audience is not Audience.ANYONE:
                user = auth.member_for(work, authorization)
                if chosen.audience is Audience.ORGANISER and not user.organiser:
                    raise forbidden()
            return chosen.handle(Request(work, user, data, query, authorization, path_id))

    def _read_body(self) -> Dict[str, object]:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise bad_request("Bad Content-Length.") from None
        if not 0 <= length <= limits.MAX_BODY:
            raise Refused(413, "The request is too large.")
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            data = json.loads(raw)
            # Refuse text that can't be stored (lone surrogates).
            json.dumps(data, ensure_ascii=False).encode("utf-8")
        except (ValueError, RecursionError):
            raise bad_request("The request body must be JSON.") from None
        if not isinstance(data, dict):
            raise bad_request("The request body must be a JSON object.")
        return data

    def _reply(self, status: int, body: Json) -> None:
        payload = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _handle

    def log_message(self, format: str, *args: object) -> None:
        log.info("%s %s", self.address_string(), format % args)


class Server(ThreadingHTTPServer):
    """One thread per request, but no more than MAX_WORKERS at once."""

    daemon_threads = True
    request_queue_size = limits.SOCKET_BACKLOG

    def __init__(self, address: Tuple[str, int], app: App) -> None:
        """Raises OSError if the port can't be opened."""
        self.app = app
        self._workers = threading.BoundedSemaphore(limits.MAX_WORKERS)
        super().__init__(address, Handler)

    # The base class types these as Any.
    def process_request(self, request: Any, client_address: Any) -> None:  # noqa: ANN401
        self._workers.acquire()
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._workers.release()
            raise

    # The base class types these as Any.
    def process_request_thread(self, request: Any, client_address: Any) -> None:  # noqa: ANN401
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._workers.release()

    # The base class types these as Any.
    def handle_error(self, request: Any, client_address: Any) -> None:  # noqa: ANN401
        log.exception("Error while serving %s", client_address)


def build_app(settings: Settings) -> App:
    """Check templates and settings, open the data folder and make sure there is an
    organiser. Raises ClubError, OSError or sqlite3.Error."""
    mail.check_templates()
    os.makedirs(settings.data_dir, exist_ok=True)
    config_file = ConfigFile(settings.data_dir, settings.organiser_email)
    config_file.create_if_missing()
    config_file.load()
    db = Database(settings.data_dir)
    clock = Clock(settings.data_dir)
    sender = mail.SENDERS[settings.mail_sender](settings.data_dir)
    with db.transaction() as store:
        members.ensure_organiser(store, settings.organiser_email)
    return App(db, clock, config_file, mail.Mailer(db, clock, sender))


def run_timer(app: App, stop: threading.Event) -> None:
    """Do the timed work until `stop` is set. Never raises: the thread must survive."""
    previous = ""
    tick = 0
    while not stop.is_set():
        tick += 1
        with logs.tagged(f"timer-{tick}"):
            try:
                queue_timed_mail(app)
                app.mailer.deliver_due()
                previous = ""
            except (ClubError, sqlite3.Error, OSError) as problem:
                if str(problem) != previous:  # don't repeat it twice a second
                    log.error("Timed work failed: %s", problem)
                previous = str(problem)
            except Exception:
                log.exception("Timed work failed unexpectedly")
        stop.wait(limits.TICK_SECONDS)


def main() -> None:
    """Start from the environment. Exits with one line saying why, if it can't."""
    logs.configure()
    try:
        settings = Settings.from_environ(os.environ)
        app = build_app(settings)
        server = Server(("127.0.0.1", settings.port), app)
    except (ClubError, OSError, sqlite3.Error) as problem:
        raise SystemExit(str(problem)) from None
    stop = threading.Event()
    threading.Thread(target=run_timer, args=(app, stop), daemon=True).start()
    log.info("Listening on http://127.0.0.1:%s", server.server_address[1])
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
