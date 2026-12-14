"""The service itself: routes a request to the right rule, one at a time."""

import re
import threading

from .clock import Clock
from .db import connect
from .errors import Refused
from .mail import Mailer
from .members import Members
from .trips import Trips

# Who may call each route.
ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"

ID = r"/(\d+)"


class App:
    def __init__(self, data_dir, organiser_email, config):
        self.lock = threading.Lock()
        self.clock = Clock(data_dir)
        self.db = connect(data_dir)
        self.mailer = Mailer(self.db, data_dir, config)
        self.members = Members(self.db, self.mailer)
        self.trips = Trips(self.db, self.mailer, self.members, config)
        with self.db:
            self.members.bootstrap(organiser_email)
        self.routes = self._routes()

    def _routes(self):
        members, trips = self.members, self.trips
        # Each handler gets a Call and returns the reply body.
        table = [
            ("GET", "/health", ANYONE, 200, lambda c: {"ok": True}),
            ("POST", "/login/request", ANYONE, 200, lambda c: members.request_login(c.body, c.now)),
            ("POST", "/login", ANYONE, 200, lambda c: members.log_in(c.body, c.now)),
            ("GET", "/members", ORGANISER, 200, lambda c: members.list_all()),
            ("POST", "/members", ORGANISER, 201, lambda c: members.add(c.body)),
            ("PATCH", "/members" + ID, ORGANISER, 200, lambda c: members.edit(c.id, c.body)),
            ("DELETE", "/members" + ID, ORGANISER, 200, self._remove_member),
            ("GET", "/trips", MEMBER, 200,
             lambda c: trips.list_all(c.user, c.now, c.query.get("past") == "true")),
            ("POST", "/trips", ORGANISER, 201, lambda c: trips.create(c.body, c.user, c.now)),
            ("GET", "/trips" + ID, MEMBER, 200, lambda c: trips.show(c.id, c.user, c.now)),
            ("PATCH", "/trips" + ID, ORGANISER, 200, lambda c: trips.change(c.id, c.body, c.now)),
            ("POST", "/trips" + ID + "/cancel", ORGANISER, 200,
             lambda c: trips.cancel(c.id, c.now)),
            ("POST", "/trips" + ID + "/signup", MEMBER, 200,
             lambda c: trips.sign_up(c.id, c.body, c.user, c.now)),
            ("POST", "/trips" + ID + "/accept", MEMBER, 200,
             lambda c: trips.accept(c.id, c.body, c.user, c.now)),
            ("POST", "/trips" + ID + "/dropout", MEMBER, 200,
             lambda c: trips.drop_out(c.id, c.body, c.user, c.now)),
        ]
        return [(method, re.compile(path), *rest) for method, path, *rest in table]

    def _remove_member(self, call):
        member = self.members.active(call.id)
        self.members.switch_off(call.id)
        self.trips.release_member(member, call.now)
        return {}

    def dispatch(self, method, path, query, session, body):
        """Carry out one request.  Returns (status, reply body)."""
        for route_method, pattern, who, status, handler in self.routes:
            match = pattern.fullmatch(path)
            if not match or route_method != method:
                continue
            with self.lock:
                now = self.clock.now()
                # Anything already due happens before this request changes things.
                self._timed_work(now)
                try:
                    with self.db:  # all of the request happens, or none of it
                        user = None
                        if who != ANYONE:
                            user = self.members.from_session(session, now)
                            if who == ORGANISER and not user["organiser"]:
                                raise Refused(403, "only organisers can do that")
                        ident = int(match[1]) if match.groups() else None
                        reply = handler(Call(user, ident, query, body, now))
                        # e.g. a place gained after reminder time: remind at once.
                        self.trips.send_due_reminders(now)
                except Refused as refusal:
                    return refusal.status, {"error": refusal.message}
                self.mailer.flush()
                return status, reply
        return 404, {"error": "no such address"}

    def tick(self):
        with self.lock:
            self._timed_work(self.clock.now())

    def _timed_work(self, now):
        with self.db:
            self.trips.send_due_reminders(now)
        self.mailer.flush()


class Call:
    def __init__(self, user, ident, query, body, now):
        self.user, self.id, self.query, self.body, self.now = user, ident, query, body, now
