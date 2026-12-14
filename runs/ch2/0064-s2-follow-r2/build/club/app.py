"""The service without the network: routes requests and runs timed work."""

import logging
import re
from urllib.parse import parse_qs, urlsplit

from . import config, mail, members
from .clock import Clock
from .db import Database
from .errors import Refused
from .trips import Trips

PUBLIC, MEMBER, ORGANISER = "public", "member", "organiser"
ROUTES = []


def route(method, pattern, who=MEMBER):
    def register(handler):
        ROUTES.append((method, re.compile(pattern.replace("{id}", r"([0-9]{1,18})") + "$"), who, handler))
        return handler
    return register


class Request:
    def __init__(self, db, now, data, query, member):
        self.db, self.now, self.data, self.query, self.member = db, now, data, query, member


class App:
    def __init__(self, data_dir, organiser_email):
        self.data_dir = data_dir
        self.database = Database(data_dir)
        self.clock = Clock(data_dir)
        self.trips = Trips(config.load(data_dir), organiser_email.strip().lower())
        with self.database.transaction() as db:
            members.ensure_first_organiser(db, organiser_email)
        mail.flush(self.database, data_dir)  # anything left over from a crash

    def tick(self):
        """Do everything that is due at the current time."""
        with self.database.lock:
            with self.database.transaction() as db:
                self.trips.run_due(db, self.clock.now())
            mail.flush(self.database, self.data_dir)

    def handle(self, method, target, authorization, data):
        """Return (status, reply) for one request. `data` is the decoded JSON object."""
        url = urlsplit(target)
        matches = [(m, pattern.match(url.path), who, handler) for m, pattern, who, handler in ROUTES]
        matches = [entry for entry in matches if entry[1]]
        if not matches:
            return 404, {"error": "There is nothing at that address."}
        for allowed, match, who, handler in matches:
            if allowed == method:
                break
        else:
            return 405, {"error": "That method is not allowed here."}
        try:
            with self.database.lock:
                self.tick()  # so the request sees the world as of now
                with self.database.transaction() as db:
                    now = self.clock.now()
                    member = None
                    if who != PUBLIC:
                        member = members.authenticate(db, authorization, now)
                    if who == ORGANISER and not member["organiser"]:
                        raise Refused(403, "Only organisers can do that.")
                    request = Request(db, now, data, parse_qs(url.query), member)
                    reply = handler(self, request, *map(int, match.groups()))
                self.tick()
            return reply if isinstance(reply, tuple) else (200, reply)
        except Refused as refusal:
            return refusal.status, {"error": refusal.message}
        except Exception:
            logging.exception("Error handling %s %s", method, url.path)
            return 500, {"error": "Something went wrong."}

    # -- routes ----------------------------------------------------------

    @route("GET", "/health", PUBLIC)
    def health(self, request):
        return {"ok": True}

    @route("POST", "/login/request", PUBLIC)
    def login_request(self, request):
        members.request_login(request.db, request.data, request.now)
        return {}

    @route("POST", "/login", PUBLIC)
    def login(self, request):
        return members.log_in(request.db, request.data, request.now)

    @route("GET", "/members", ORGANISER)
    def list_members(self, request):
        return {"members": members.listing(request.db)}

    @route("POST", "/members", ORGANISER)
    def add_member(self, request):
        return 201, {"id": members.add(request.db, request.data)}

    @route("PATCH", "/members/{id}", ORGANISER)
    def update_member(self, request, member_id):
        members.update(request.db, member_id, request.data)
        return {}

    @route("DELETE", "/members/{id}", ORGANISER)
    def remove_member(self, request, member_id):
        self.trips.remove_member(request.db, member_id, request.now)
        return {}

    @route("GET", "/trips")
    def list_trips(self, request):
        include_past = request.query.get("past", [""])[0].lower() in ("1", "true", "yes")
        return {"trips": self.trips.listing(request.db, request.now, include_past)}

    @route("POST", "/trips", ORGANISER)
    def create_trip(self, request):
        return 201, {"id": self.trips.create(request.db, request.data, request.member, request.now)}

    @route("GET", "/trips/{id}")
    def show_trip(self, request, trip_id):
        return self.trips.detail(request.db, trip_id, request.member)

    @route("PATCH", "/trips/{id}", ORGANISER)
    def update_trip(self, request, trip_id):
        self.trips.update(request.db, trip_id, request.data, request.now)
        return {}

    @route("POST", "/trips/{id}/cancel", ORGANISER)
    def cancel_trip(self, request, trip_id):
        self.trips.cancel(request.db, trip_id, request.now)
        return {}

    def _subject(self, request):
        """Whom a booking call is about: the caller, or (organisers only) `member_id`."""
        member_id = request.data.get("member_id")
        if member_id is None or (type(member_id) is int and member_id == request.member["id"]):
            return request.member
        if not request.member["organiser"]:
            raise Refused(403, "Only organisers can do that for someone else.")
        return members.get(request.db, member_id)

    @route("POST", "/trips/{id}/signup")
    def sign_up(self, request, trip_id):
        return self.trips.sign_up(request.db, trip_id, self._subject(request), request.data, request.now)

    @route("POST", "/trips/{id}/accept")
    def accept(self, request, trip_id):
        return self.trips.accept(request.db, trip_id, self._subject(request), request.data, request.now)

    @route("POST", "/trips/{id}/dropout")
    def drop_out(self, request, trip_id):
        self.trips.drop_out(request.db, trip_id, self._subject(request), request.now)
        return {}
