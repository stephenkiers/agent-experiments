"""Ties the pieces together: one lock, one transaction per request or clock tick."""

import logging
import re
import threading
from dataclasses import dataclass

from . import bookings, members, store, trips, waitlist
from .clock import Clock
from .errors import Refused
from .mail import Mailer

ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"

ID = r"(\d{1,15})"
ROUTES = [
    ("POST", r"/login/request", ANYONE, members.request_link),
    ("POST", r"/login", ANYONE, members.log_in),
    ("GET", r"/members", ORGANISER, members.listing),
    ("POST", r"/members", ORGANISER, members.add),
    ("DELETE", rf"/members/{ID}", ORGANISER, members.remove),
    ("GET", r"/trips", MEMBER, trips.listing),
    ("POST", r"/trips", ORGANISER, trips.create),
    ("GET", rf"/trips/{ID}", MEMBER, trips.show),
    ("PATCH", rf"/trips/{ID}", ORGANISER, trips.update),
    ("POST", rf"/trips/{ID}/cancel", ORGANISER, trips.cancel),
    ("POST", rf"/trips/{ID}/signup", MEMBER, bookings.sign_up),
    ("POST", rf"/trips/{ID}/accept", MEMBER, bookings.accept),
    ("POST", rf"/trips/{ID}/dropout", MEMBER, bookings.drop_out),
]


@dataclass
class Request:
    body: dict
    query: dict
    now: float
    member: object = None  # the signed-in member's row


class App:
    def __init__(self, data_dir, config, organiser_email):
        self.config = config
        self.db = store.connect(data_dir)
        self.clock = Clock(data_dir)
        self.mail = Mailer(self.db, data_dir, config)
        self._lock = threading.Lock()
        with store.transaction(self.db):
            members.ensure_first_organiser(self, organiser_email)

    def tick(self):
        """Do whatever has fallen due."""
        with self._lock:
            with store.transaction(self.db):
                waitlist.run_due(self, self.clock.now())
            self.mail.flush()

    def run_timer(self, stop, interval=0.25):
        while not stop.wait(interval):
            try:
                self.tick()
            except Exception:
                logging.exception("timed work failed; will try again")

    def handle(self, method, path, query, session, body):
        for route_method, pattern, who, action in ROUTES:
            match = re.fullmatch(pattern, path)
            if match and method == route_method:
                break
        else:
            raise Refused(404, "there is nothing at that address")

        # Bring things up to date first: the clock may have moved since the last tick.
        self.tick()
        with self._lock:
            with store.transaction(self.db):
                request = Request(body=body, query=query, now=self.clock.now())
                if who != ANYONE:
                    request.member = members.signed_in(self, session, request.now)
                    if who == ORGANISER and not request.member["organiser"]:
                        raise Refused(403, "only organisers can do that")
                result = action(self, request, *map(int, match.groups()))
                waitlist.run_due(self, request.now)
            try:
                self.mail.flush()
            except OSError:
                # The change is saved and the mail still queued; the timer retries.
                logging.exception("could not write mail yet")
        return result
