"""Routes each request to the rule that handles it. Knows nothing about sockets or SQL."""

from __future__ import annotations

import os
import re
import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable, Dict, List, Optional, Pattern, Tuple
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, fields, history, members, reminders, trips
from .clock import Clock
from .config import Config
from .context import Club, get_member, get_trip
from .errors import ClubError, Refused
from .logs import TIMER_ID, log, log_unexpected, request_scope
from .mail import Mailer, Templates, load_sender
from .models import Json, Member, Role
from .store.database import Database

TICK_SECONDS = 0.5
PURGE_INTERVAL = timedelta(hours=1)
# How long close() waits for timed work (perhaps a slow mail send) to finish.
TIMER_STOP_SECONDS = 30


@dataclass(frozen=True)
class Request:
    """One call, inside its transaction. `member` is None only on open routes."""

    club: Club
    conn: sqlite3.Connection
    member: Optional[Member]
    ids: List[int]
    body: Json
    query: Dict[str, List[str]]
    authorization: Optional[str]

    @property
    def caller(self) -> Member:
        """The logged-in member; only for routes that require a login."""
        assert self.member is not None, "only for routes that require a login"
        return self.member


Reply = Tuple[int, Json]
Handler = Callable[[Request], Reply]

ROUTES: List[Tuple[str, Pattern[str], Role, Handler]] = []


def route(method: str, pattern: str, role: Role = Role.MEMBER) -> Callable[[Handler], Handler]:
    """Register a handler for a method and path; `{id}` matches a number."""
    def register(function: Handler) -> Handler:
        compiled = re.compile(pattern.replace("{id}", r"(\d{1,18})"))
        ROUTES.append((method, compiled, role, function))
        return function
    return register


@route("GET", "/health", Role.ANYONE)
def health(request: Request) -> Reply:
    """Open to anyone; only says the server is up."""
    return 200, {"ok": True}


@route("POST", "/login/request", Role.ANYONE)
def login_request(request: Request) -> Reply:
    """Raises Refused (400)."""
    return 200, auth.request_link(request.club, request.conn, request.body)


@route("POST", "/login", Role.ANYONE)
def login(request: Request) -> Reply:
    """Raises Refused (401)."""
    return 200, auth.log_in(request.club, request.conn, request.body)


@route("POST", "/logout")
def logout(request: Request) -> Reply:
    """Raises Refused (400)."""
    auth.log_out(request.conn, request.caller, request.authorization, request.body)
    return 200, {}


@route("GET", "/me")
def me(request: Request) -> Reply:
    """The caller's own record."""
    return 200, members.public(request.caller)


@route("GET", "/members", Role.ORGANISER)
def list_members(request: Request) -> Reply:
    """Raises Refused (400) for a bad limit or offset."""
    return 200, {"members": members.list_page(request.conn, fields.page(request.query))}


@route("POST", "/members", Role.ORGANISER)
def add_member(request: Request) -> Reply:
    """Raises Refused; see members.add."""
    return 201, {"id": members.add(request.club, request.conn, request.caller, request.body)}


@route("PATCH", "/members/{id}")
def change_member(request: Request) -> Reply:
    """Raises Refused; see members.update."""
    members.update(request.club, request.conn, request.caller, request.ids[0], request.body)
    return 200, members.public(get_member(request.conn, request.ids[0]))


@route("DELETE", "/members/{id}", Role.ORGANISER)
def remove_member(request: Request) -> Reply:
    """Raises Refused; see members.remove."""
    members.remove(request.club, request.conn, request.caller, request.ids[0])
    return 200, {}


@route("GET", "/trips")
def list_trips(request: Request) -> Reply:
    """Raises Refused (400) for a bad limit or offset."""
    include_past = request.query.get("past", [""])[0] in ("1", "true")
    found = trips.list_page(request.club, request.conn, request.caller, include_past,
                            fields.page(request.query))
    return 200, {"trips": found}


@route("POST", "/trips", Role.ORGANISER)
def create_trip(request: Request) -> Reply:
    """Raises Refused; see trips.create."""
    return 201, {"id": trips.create(request.club, request.conn, request.caller, request.body)}


def _show(request: Request) -> Json:
    trip = get_trip(request.conn, request.ids[0])
    return trips.view(request.club, request.conn, request.caller, trip, detail=True)


@route("GET", "/trips/{id}")
def show_trip(request: Request) -> Reply:
    """Raises Refused (404)."""
    return 200, _show(request)


@route("PATCH", "/trips/{id}", Role.ORGANISER)
def change_trip(request: Request) -> Reply:
    """Raises Refused; see trips.update."""
    trips.update(request.club, request.conn, request.caller, request.ids[0], request.body)
    return 200, _show(request)


@route("POST", "/trips/{id}/cancel", Role.ORGANISER)
def cancel_trip(request: Request) -> Reply:
    """Raises Refused; see trips.cancel."""
    trips.cancel(request.club, request.conn, request.caller, request.ids[0], request.body)
    return 200, {}


@route("POST", "/trips/{id}/signup")
def signup(request: Request) -> Reply:
    """Raises Refused; see bookings.signup."""
    return 200, bookings.signup(request.club, request.conn, request.caller, request.ids[0],
                                fields.signup_request(request.body))


@route("POST", "/trips/{id}/dropout")
def dropout(request: Request) -> Reply:
    """Raises Refused; see bookings.dropout."""
    bookings.dropout(request.club, request.conn, request.caller, request.ids[0],
                     fields.dropout_request(request.body))
    return 200, {}


@route("POST", "/trips/{id}/accept")
def accept(request: Request) -> Reply:
    """Raises Refused; see bookings.accept."""
    return 200, bookings.accept(request.club, request.conn, request.caller, request.ids[0],
                                fields.accept_request(request.body))


@route("GET", "/log", Role.ORGANISER)
def show_log(request: Request) -> Reply:
    """Raises Refused (400) for a bad limit or offset."""
    entries = history.log_page(request.club, request.conn, fields.page(request.query))
    return 200, {"log": entries}


@route("GET", "/mail/failures", Role.ORGANISER)
def mail_failures(request: Request) -> Reply:
    """Raises Refused (400) for a bad limit or offset."""
    return 200, {"failures": history.failures_page(request.conn, fields.page(request.query))}


def _find_route(method: str, path: str) -> Optional[Tuple[List[int], Role, Handler]]:
    for route_method, pattern, role, function in ROUTES:
        match = pattern.fullmatch(path)
        if match and route_method == method:
            return [int(i) for i in match.groups()], role, function
    return None


class App:
    def __init__(self, data_dir: str, organiser_email: str = "", mail_sender: str = "") -> None:
        """Check the settings and open the data in `data_dir`.

        `organiser_email` is already checked, or empty. Raises StartupError (or
        its ConfigError), TemplateError, OSError and sqlite3.Error.
        """
        os.makedirs(data_dir, exist_ok=True)
        config = Config(data_dir, organiser_email)
        clock = Clock(data_dir)
        sender = load_sender(mail_sender, data_dir)
        templates = Templates()
        db = Database(data_dir)
        self.club = Club(db, clock, config, Mailer(db, clock, config, sender, templates))
        try:
            members.ensure_first_organiser(db, organiser_email)
        except BaseException:
            db.close()
            raise
        self._stop = threading.Event()
        self._timer: Optional[threading.Thread] = None
        self._purged_at: Optional[datetime] = None

    def start_timer(self) -> None:
        """Run timed work in the background until close()."""
        self._timer = threading.Thread(target=self._run_timer, name="timer", daemon=True)
        self._timer.start()

    def close(self) -> None:
        """Stop the timer and close the database. No requests may be in progress."""
        self._stop.set()
        if self._timer:
            self._timer.join(TIMER_STOP_SECONDS)
        self.club.db.close()

    def _run_timer(self) -> None:
        with request_scope(TIMER_ID):
            while not self._stop.wait(TICK_SECONDS):
                with log_unexpected("doing timed work"):
                    self.run_due_work()

    def run_due_work(self) -> None:
        """Queue due reminders, send waiting mail and, now and then, clear out old records.

        Raises ClockError, OSError and sqlite3.Error.
        """
        with self.club.db.transaction() as conn:
            reminders.queue_due(self.club, conn)
        self.club.mailer.flush()
        now = self.club.now()
        if self._purged_at is None or abs(now - self._purged_at) >= PURGE_INTERVAL:
            with self.club.db.transaction() as conn:
                history.purge(self.club, conn)
            self._purged_at = now

    def handle(self, method: str, target: str, body: Optional[Json] = None,
               authorization: Optional[str] = None) -> Reply:
        """Answer one call: (status, reply). Error replies carry a request_id.

        Refusals become 4xx replies. Raises ClockError, OSError and sqlite3.Error
        when the call itself cannot be carried out (nothing is then saved).
        """
        with request_scope() as identifier:
            status, reply = self._dispatch(method, target, body or {}, authorization)
            if status >= 400:
                reply = dict(reply, request_id=identifier)
            elif method != "GET":
                self._after_change(method, urlsplit(target).path)
            return status, reply

    def _dispatch(self, method: str, target: str, body: Json,
                  authorization: Optional[str]) -> Reply:
        url = urlsplit(target)
        found = _find_route(method, url.path.rstrip("/") or "/")
        if found is None:
            return 404, {"error": "There is nothing at that address."}
        ids, role, function = found
        try:
            with self.club.db.transaction() as conn:
                member = None
                if role != Role.ANYONE:
                    member = auth.authenticate(self.club, conn, authorization)
                    if role == Role.ORGANISER and not member.organiser:
                        raise Refused(403, "Only organisers can do that.")
                return function(Request(self.club, conn, member, ids, body, parse_qs(url.query),
                                        authorization))
        except Refused as error:
            return error.status, {"error": error.message}

    def _after_change(self, method: str, path: str) -> None:
        """Send this request's mail (and any reminder now due) before replying.

        The change is already saved, so nothing that goes wrong here may turn
        the reply into an error.
        """
        doing = f"sending mail after {method} {path}; the timer will try again"
        with log_unexpected(doing):
            try:
                self.run_due_work()
            except (sqlite3.Error, OSError, ClubError) as error:
                log.error("failed %s: %s", doing, error)
