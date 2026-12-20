"""Puts the parts together: routes each request, and runs the timed work."""
import json
import os
import re
import sys
import threading
import traceback
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlsplit

from . import backup
from . import config as settings
from .accounts import Accounts
from .clock import Clock
from .db import Database
from .errors import Refused, invalid
from .history import History
from .mail import Mailer
from .trips import Trips

ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ID = r"(\d{1,18})"


class Request:
    def __init__(self, body, query, session, user, now):
        self.body, self.query, self.session = body, query, session
        self.user, self.now = user, now


class App:
    def __init__(self, data_dir, organiser_email, import_file=None):
        os.makedirs(data_dir, exist_ok=True)
        self.log_path = os.path.join(data_dir, "server.log")
        self.config = settings.load(data_dir)
        self.clock = Clock(data_dir)
        self.db = Database(data_dir)
        self.history = History(self.db)
        self.mailer = Mailer(data_dir, self.db, self.config, self.clock.now, self.log)
        self.accounts = Accounts(self.db, self.config, self.mailer, self.history)
        self.trips = Trips(self.db, self.config, self.mailer, self.accounts, self.history)
        if import_file and not backup.load(self.db, import_file):
            self.log("IMPORT_FILE ignored: the club already has members.")
        if self.db.one("SELECT 1 FROM members") is None and not organiser_email:
            raise settings.ConfigError("Set ORGANISER_EMAIL for the first start.")
        self.accounts.create_first_organiser(organiser_email)
        self.stopped = threading.Event()
        self.timer = None
        self.routes = [(method, re.compile(path), who, handler) for method, path, who, handler in (
            ("GET", "/health", ANYONE, lambda r: {}),
            ("POST", "/login/request", ANYONE, self.request_link),
            ("POST", "/login", ANYONE,
             lambda r: self.accounts.log_in(r.body.get("token"), r.now)),
            ("POST", "/logout", MEMBER, lambda r: self.accounts.log_out(r.session)),
            ("POST", "/logout/all", MEMBER,
             lambda r: self.accounts.log_out_everywhere(r.user["id"])),
            ("GET", "/members", ORGANISER, lambda r: {"members": self.accounts.listing()}),
            ("POST", "/members", ORGANISER,
             lambda r: (201, {"id": self.accounts.add(r.body, r.user, r.now)})),
            ("PATCH", f"/members/{ID}", ORGANISER,
             lambda r, i: self.accounts.change(i, r.body, r.user, r.now)),
            ("DELETE", f"/members/{ID}", ORGANISER, self.remove_member),
            ("GET", "/me/trips", MEMBER,
             lambda r: {"trips": self.trips.booked(r.user["id"], r.now)}),
            ("GET", "/trips", MEMBER, lambda r: {"trips": self.trips.listing(
                r.user, r.now, r.query.get("past") == ["true"])}),
            ("POST", "/trips", ORGANISER,
             lambda r: (201, {"id": self.trips.create(r.body, r.user, r.now)})),
            ("GET", f"/trips/{ID}", MEMBER, lambda r, i: self.trips.describe(
                self.trips.get(i), r.user, r.now, detail=True)),
            ("PATCH", f"/trips/{ID}", ORGANISER,
             lambda r, i: self.trips.change(i, r.body, r.user, r.now)),
            ("POST", f"/trips/{ID}/copy", ORGANISER,
             lambda r, i: (201, {"id": self.trips.copy(i, r.body, r.user, r.now)})),
            ("POST", f"/trips/{ID}/cancel", ORGANISER,
             lambda r, i: self.trips.cancel(i, r.user, r.now)),
            ("POST", f"/trips/{ID}/reopen", ORGANISER,
             lambda r, i: self.trips.reopen(i, r.user, r.now)),
            ("POST", f"/trips/{ID}/signup", MEMBER, lambda r, i: self.trips.sign_up(
                i, self.subject(r), r.user, r.body.get("guest_name"), r.now)),
            ("POST", f"/trips/{ID}/dropout", MEMBER,
             lambda r, i: self.trips.drop_out(i, self.subject(r), r.user, r.now)),
            ("POST", f"/trips/{ID}/accept", MEMBER,
             lambda r, i: self.trips.accept(i, self.subject(r), r.user, r.now)),
            ("DELETE", f"/trips/{ID}/guest", MEMBER,
             lambda r, i: self.trips.remove_guest(i, self.subject(r), r.user, r.now)),
            ("GET", "/stats", ORGANISER, lambda r: {
                "members": self.accounts.count(), **self.trips.totals(r.now)}),
            ("GET", "/export", ORGANISER, lambda r: backup.export(self.db)),
            ("GET", "/log", ORGANISER, lambda r: {"log": self.history.entries()}),
            ("GET", "/mail/failures", ORGANISER,
             lambda r: {"failures": self.mailer.failures()}),
        )]

    def log(self, text):
        line = f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ} {text}\n"
        sys.stderr.write(line)
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(line)

    # Handlers that need more than one part

    def request_link(self, request):
        self.accounts.request_link(request.body.get("email"), request.now)

    def remove_member(self, request, member_id):
        member = self.accounts.get(member_id)
        if self.accounts.switch_off(member_id, request.user, request.now):
            self.trips.release(member, request.user, request.now)

    def subject(self, request):
        """The member a booking call is about: the caller, or member_id for organisers."""
        member_id = request.body.get("member_id")
        if member_id is None or member_id == request.user["id"]:
            return request.user
        if not request.user["organiser"]:
            raise Refused(403, "forbidden", "Only organisers can do that for someone else.")
        member = self.accounts.get(member_id)
        if not member["active"]:
            raise Refused(409, "member_inactive", "That member has been removed.")
        return member

    # Requests

    def handle(self, method, target, authorization, raw_body):
        """Return (status, reply dict) for one request."""
        try:
            status, reply = self._dispatch(method, target, authorization, raw_body)
        except Refused as refusal:
            return refusal.status, {"error": refusal.code, "message": refusal.message}
        except Exception:
            self.log(f"{method} {urlsplit(target).path} failed:\n{traceback.format_exc()}")
            return 500, {"error": "server_error", "message": "Something went wrong."}
        if method != "GET":
            try:
                self.mailer.flush()
            except Exception:
                # The action is saved and the mail stays queued, so still report success.
                self.log(f"sending mail:\n{traceback.format_exc()}")
        return status, reply

    def _dispatch(self, method, target, authorization, raw_body):
        url = urlsplit(target)
        for route_method, pattern, who, handler in self.routes:
            match = pattern.fullmatch(url.path)
            if match and route_method == method:
                break
        else:
            raise Refused(404, "not_found", "There is nothing at that address.")
        try:
            body = json.loads(raw_body) if raw_body.strip() else {}
            json.dumps(body, ensure_ascii=False).encode()  # refuses unpaired surrogates
        except (ValueError, RecursionError):
            raise invalid("The request body is not valid JSON.")
        if not isinstance(body, dict):
            raise invalid("The request body must be a JSON object.")
        with self.db.transaction():
            now = self.clock.now()
            session = user = None
            if who != ANYONE:
                scheme, _, session = (authorization or "").partition(" ")
                user = self.accounts.signed_in(session.strip() if scheme == "Bearer" else None,
                                               now)
                session = session.strip()
                if who == ORGANISER and not user["organiser"]:
                    raise Refused(403, "forbidden", "Only organisers can do that.")
            request = Request(body, parse_qs(url.query), session, user, now)
            result = handler(request, *map(int, match.groups()))
        if isinstance(result, tuple):
            return result
        return 200, result if result is not None else {}

    # Timed work

    def tick(self):
        """Do whatever has fallen due, then send any mail that is waiting."""
        with self.db.transaction():
            self.trips.settle_all(self.clock.now())
        self.mailer.deliver()

    def start(self):
        """Run the timer and the mail sender in the background."""
        self.mailer.start()
        self.timer = threading.Thread(target=self._run_timer, daemon=True)
        self.timer.start()

    def _run_timer(self):
        while not self.stopped.is_set():
            try:
                with self.db.transaction():
                    self.trips.settle_all(self.clock.now())
            except Exception:
                self.log(f"timed work failed:\n{traceback.format_exc()}")
            self.stopped.wait(0.5)

    def close(self):
        if self.stopped.is_set():
            return
        self.stopped.set()
        if self.timer:
            self.timer.join(timeout=2)
        self.mailer.stop()
        self.db.close()
