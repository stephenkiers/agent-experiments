"""The service without the network: routing, transactions and timed work."""

import logging
import os
import re
import threading
from urllib.parse import parse_qs, urlsplit

from . import mail, members, trips
from .clock import Clock
from .config import Config
from .context import Context
from .db import Database
from .errors import Refused

log = logging.getLogger(__name__)

TICK_SECONDS = 0.5

# Who may call a route.
ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"

ID = r"(\d{1,15})"
ROUTES = [(method, re.compile(pattern), who, handler) for method, pattern, who, handler in [
    ("POST", r"/login/request", ANYONE, members.request_link),
    ("POST", r"/login", ANYONE, members.log_in),
    ("POST", r"/logout", MEMBER, members.log_out),
    ("POST", r"/logout/everywhere", MEMBER, members.log_out_everywhere),
    ("GET", r"/members", ORGANISER, members.listing),
    ("POST", r"/members", ORGANISER, members.add),
    ("DELETE", rf"/members/{ID}", ORGANISER, members.remove),
    ("GET", r"/trips", MEMBER, trips.listing),
    ("POST", r"/trips", ORGANISER, trips.create),
    ("GET", rf"/trips/{ID}", MEMBER, trips.show),
    ("PATCH", rf"/trips/{ID}", ORGANISER, trips.edit),
    ("POST", rf"/trips/{ID}/cancel", ORGANISER, trips.cancel),
    ("POST", rf"/trips/{ID}/signup", MEMBER, trips.signup),
    ("POST", rf"/trips/{ID}/dropout", MEMBER, trips.dropout),
    ("POST", rf"/trips/{ID}/accept", MEMBER, trips.accept),
    ("GET", r"/log", ORGANISER, trips.history),
    ("GET", r"/mail/failures", ORGANISER, lambda ctx, body: (200, {"failures": mail.failures(ctx)})),
]]


class App:
    def __init__(self, data_dir, organiser_email, mail_sender=None):
        os.makedirs(data_dir, exist_ok=True)
        self.config = Config.load(data_dir)
        sender = mail.load_sender(mail_sender or self.config.mail_sender)
        self.clock = Clock(data_dir)
        self.database = Database(data_dir)
        self.delivery = mail.Delivery(self.database, self.clock, sender, data_dir)
        with self.database.transaction() as db:
            members.seed_first_organiser(self._context(db), organiser_email)
        self._worker = None
        self._stopping = False
        self._wake = threading.Event()
        self._progress = threading.Condition()
        self._asked = self._done = 0

    def _context(self, db):
        return Context(db, self.clock.now(), self.config)

    def handle(self, method, target, authorization, body):
        """Carry out one request and return (status, reply)."""
        url = urlsplit(target)
        path = url.path.rstrip("/") or "/"
        if method == "GET" and path == "/health":
            return 200, {"status": "ok"}
        allowed_methods = set()
        for route_method, pattern, who, handler in ROUTES:
            match = pattern.fullmatch(path)
            if not match:
                continue
            allowed_methods.add(route_method)
            if route_method != method:
                continue
            args = [int(g) for g in match.groups()]
            options = {}
            if handler is trips.listing:
                past = parse_qs(url.query).get("past", [""])[0]
                options["include_past"] = past.lower() in ("1", "true", "yes")
            try:
                with self.database.transaction() as db:
                    ctx = self._context(db)
                    if who != ANYONE:
                        members.authenticate(ctx, authorization)
                    if who == ORGANISER and not ctx.user["organiser"]:
                        raise Refused(403, "Only organisers can do that.")
                    result = handler(ctx, body, *args, **options)
                    if method != "GET":
                        # e.g. a late sign-up is reminded straight away
                        trips.queue_due_reminders(ctx)
            except Refused as refusal:
                return refusal.status, {"error": refusal.message}
            if method != "GET":
                self._flush_mail()
            return result
        if allowed_methods:
            return 405, {"error": "That method is not supported here."}
        return 404, {"error": "There is nothing at that address."}

    # --- timed work and mail ---

    def tick(self):
        """Do whatever is due now: queue reminders, then send queued mail."""
        with self.database.transaction() as db:
            trips.queue_due_reminders(self._context(db))
        self.delivery.run()

    def start(self):
        self._worker = threading.Thread(target=self._work, name="timed-work", daemon=True)
        self._worker.start()

    def stop(self):
        self._stopping = True
        self._wake.set()
        if self._worker:
            self._worker.join(timeout=10)
        if not (self._worker and self._worker.is_alive()):
            self.database.close()

    def _work(self):
        while not self._stopping:
            with self._progress:
                asked = self._asked
            try:
                self.tick()
            except Exception:
                log.exception("Timed work failed; will try again")
            with self._progress:
                self._done = asked
                self._progress.notify_all()
            self._wake.wait(TICK_SECONDS)
            self._wake.clear()

    def _flush_mail(self):
        """Give new mail a moment to go before replying, without waiting on a slow mail service."""
        if not self._worker:
            self.delivery.run()
            return
        with self._progress:
            self._asked += 1
            mine = self._asked
            self._wake.set()
            self._progress.wait_for(lambda: self._done >= mine, timeout=1.0)
