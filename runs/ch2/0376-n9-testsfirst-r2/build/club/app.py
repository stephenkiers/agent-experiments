"""Ties the parts together: start-up, routing of requests, and the timer for timed work."""
import json
import re
import sys
import threading
import traceback
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import accounts, bookings, members, settings, times, trips
from .context import Context
from .db import Database
from .errors import Refused, bad
from .mail import Mailer, Outbox, Plugged

ROOT = Path(__file__).resolve().parent.parent
TICK_SECONDS = 0.25


def read_log(ctx):
    def address(member_id):
        if member_id is None:
            return None
        member = bookings.member_row(ctx, member_id)
        return member["email"] or members.FORMER
    return {"log": [{"at": times.iso(e["at"]), "by": address(e["by_id"]), "action": e["action"],
                     "member": address(e["member_id"]), "trip_id": e["trip_id"]}
                    for e in ctx.all("SELECT * FROM log ORDER BY id")]}


def mail_failures(ctx):
    rows = ctx.all("SELECT * FROM mail WHERE attempts>0 ORDER BY id")
    return {"failures": [{"to": r["recipient"], "subject": r["subject"], "kind": r["kind"],
                          "attempts": r["attempts"],
                          "first_failed_at": times.iso(r["first_failed_at"]),
                          "last_error": r["last_error"], "retrying": bool(r["retrying"])}
                         for r in rows]}


# (method, path, who may call, handler(ctx, request) -> reply, success status)
ANYONE, MEMBER, ORGANISER = 0, 1, 2
ID = r"(\d{1,15})"
ROUTES = [
    ("GET", "/health", ANYONE, lambda c, r: {}, 200),
    ("POST", "/login/request", ANYONE, lambda c, r: accounts.request_link(c, r.body), 200),
    ("POST", "/login", ANYONE, lambda c, r: accounts.log_in(c, r.body), 200),
    ("POST", "/logout", MEMBER, lambda c, r: accounts.log_out(c, r.session), 200),
    ("POST", "/logout/all", MEMBER, lambda c, r: accounts.log_out_everywhere(c), 200),
    ("GET", "/me", MEMBER, lambda c, r: members.me(c), 200),
    ("GET", "/me/trips", MEMBER, lambda c, r: trips.mine(c), 200),
    ("GET", "/members", ORGANISER, lambda c, r: members.listing(c), 200),
    ("POST", "/members", ORGANISER, lambda c, r: members.add(c, r.body), 201),
    ("PATCH", f"/members/{ID}", MEMBER, lambda c, r: members.change(c, r.id, r.body), 200),
    ("DELETE", f"/members/{ID}", ORGANISER, lambda c, r: members.remove(c, r.id), 200),
    ("POST", f"/members/{ID}/erase", ORGANISER, lambda c, r: members.erase(c, r.id), 200),
    ("GET", "/trips", MEMBER, lambda c, r: trips.listing(c, r.past), 200),
    ("POST", "/trips", ORGANISER, lambda c, r: trips.create(c, r.body), 201),
    ("GET", f"/trips/{ID}", MEMBER, lambda c, r: trips.show(c, r.id), 200),
    ("PATCH", f"/trips/{ID}", ORGANISER, lambda c, r: trips.change(c, r.id, r.body), 200),
    ("POST", f"/trips/{ID}/cancel", ORGANISER, lambda c, r: trips.cancel(c, r.id, r.body), 200),
    ("POST", f"/trips/{ID}/reopen", ORGANISER, lambda c, r: trips.reopen(c, r.id), 200),
    ("POST", f"/trips/{ID}/copy", ORGANISER, lambda c, r: trips.copy(c, r.id, r.body), 201),
    ("POST", f"/trips/{ID}/signup", MEMBER, lambda c, r: bookings.sign_up(c, r.id, r.body), 200),
    ("POST", f"/trips/{ID}/dropout", MEMBER, lambda c, r: bookings.drop_out(c, r.id, r.body), 200),
    ("POST", f"/trips/{ID}/accept", MEMBER, lambda c, r: bookings.accept(c, r.id, r.body), 200),
    ("GET", "/stats", ORGANISER, lambda c, r: trips.stats(c), 200),
    ("GET", "/log", ORGANISER, lambda c, r: read_log(c), 200),
    ("GET", "/mail/failures", ORGANISER, lambda c, r: mail_failures(c), 200),
]


class Request:
    def __init__(self, raw_body, query, match):
        try:
            self.body = json.loads(raw_body) if raw_body.strip() else {}
        except (ValueError, RecursionError):
            raise bad("The request body is not valid JSON.")
        if not isinstance(self.body, dict):
            raise bad("The request body must be a JSON object.")
        self.id = int(match.group(1)) if match.groups() else None
        self.past = parse_qs(query).get("past", [""])[0].lower() == "true"
        self.session = None


class App:
    def __init__(self, env):
        """Load everything. Raises settings.StartupError with a message for whoever runs it."""
        if not env.get("DATA_DIR"):
            raise settings.StartupError("DATA_DIR must be set to the folder for the data.")
        self.data = Path(env["DATA_DIR"])
        self.data.mkdir(parents=True, exist_ok=True)
        self.templates = Path(env.get("TEMPLATES_DIR") or ROOT / "templates")
        self.config = settings.load(self.data)
        self.clock = times.Clock(self.data)
        name = env.get("MAIL_SENDER")
        sender = Plugged(name) if name else Outbox(self.data)
        # A request waits for the outbox to be written, but never for an outside mail service.
        self.wait_for_mail = not name
        self.db = Database(self.data / "club.db")
        self._first_start(env.get("ORGANISER_EMAIL", ""))
        self.mailer = Mailer(self.db, self.clock, self.config, sender, self.log_error)
        self.stopping = threading.Event()
        self.timer = threading.Thread(target=self._tick, daemon=True)

    def _context(self, conn):
        return Context(conn, self.clock.now(), self.config, self.templates, self.log_error)

    def _first_start(self, organiser_email):
        with self.db.transaction() as conn:
            if conn.execute("SELECT 1 FROM members").fetchone():
                return
            try:
                members.create_first_organiser(self._context(conn), organiser_email)
            except Refused:
                raise settings.StartupError("ORGANISER_EMAIL must be the first organiser's address.")

    def log_error(self, message):
        line = f"{times.iso(self.clock.now())} {message}\n"
        sys.stderr.write(line)
        with open(self.data / "error.log", "a", encoding="utf-8") as f:
            f.write(line)

    def start(self):
        self.mailer.start()
        self.timer.start()

    def stop(self):
        self.stopping.set()
        self.timer.join(5)
        self.mailer.stop()
        self.db.close()

    def run_due(self):
        with self.db.transaction() as conn:
            bookings.run_due(self._context(conn))

    def _tick(self):
        while not self.stopping.is_set():
            try:
                self.run_due()
            except Exception:
                self.log_error("Timed work failed:\n" + traceback.format_exc())
            self.stopping.wait(TICK_SECONDS)

    def handle(self, method, target, authorization, raw_body):
        """One request. Returns (status, reply)."""
        try:
            status, reply = self._dispatch(method, target, authorization, raw_body)
        except Refused as no:
            return no.status, {"error": no.code, "message": no.message}
        except Exception:
            self.log_error("Request failed:\n" + traceback.format_exc())
            return 500, {"error": "server_error", "message": "Something went wrong on our side."}
        if method != "GET":
            self.mailer.flush(wait=self.wait_for_mail)
        return status, reply

    def _dispatch(self, method, target, authorization, raw_body):
        url = urlsplit(target)
        for verb, pattern, who, handler, success in ROUTES:
            match = re.fullmatch(pattern, url.path)
            if verb == method and match:
                break
        else:
            raise Refused("not_found", "There is nothing at that address.")
        if url.path != "/health":
            self.run_due()      # so the request sees everything that is due by now
        with self.db.transaction() as conn:
            ctx = self._context(conn)
            session = None
            if who != ANYONE:
                session = accounts.authenticate(ctx, authorization)
                if who == ORGANISER and not ctx.user["organiser"]:
                    raise Refused("not_allowed", "Only an organiser can do that.")
            request = Request(raw_body, url.query, match)
            request.session = session
            reply = handler(ctx, request)
            if method != "GET":
                bookings.run_due(ctx)   # e.g. the reminder for a last-minute place
        return success, reply
