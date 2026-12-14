"""The calls the service answers. Knows nothing about sockets: see web.py."""

import json
import logging
import re
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, members, portability, timers, trips
from .errors import Refused
from .mail import redact

PUBLIC, MEMBER, ORGANISER = "public", "member", "organiser"
ROUTES = []


def route(method, pattern, access):
    def register(handler):
        ROUTES.append((method, re.compile(pattern), access, handler))
        return handler
    return register


class Request:
    def __init__(self, app, body, query, now):
        self.service = app.service
        self.auth = app.auth
        self.body = body
        self.query = query
        self.now = now
        self.caller = None
        self.headers = {}


@route("GET", r"/health", PUBLIC)
def health(request):
    return 200, {"status": "ok"}


@route("POST", r"/login/request", PUBLIC)
def request_link(request):
    return 200, request.auth.request_link(request.service, request.body, request.now)


@route("POST", r"/login", PUBLIC)
def log_in(request):
    return 200, request.auth.log_in(request.service, request.body, request.now)


@route("GET", r"/members", ORGANISER)
def list_members(request):
    return 200, {"members": members.listing(request.service)}


@route("POST", r"/members", ORGANISER)
def add_member(request):
    member_id = members.add(request.service, request.caller, request.body, request.now)
    return 201, {"id": member_id}


@route("DELETE", r"/members/(\d{1,15})", ORGANISER)
def remove_member(request, member_id):
    members.remove(request.service, request.caller, member_id, request.now)
    return 200, {}


@route("POST", r"/trips", ORGANISER)
def create_trip(request):
    trip_id = trips.create(request.service, request.caller, request.body, request.now)
    return 201, {"id": trip_id}


@route("GET", r"/trips", MEMBER)
def list_trips(request):
    past = request.query.get("past", [""])[0].lower() in ("1", "true", "yes")
    return 200, {"trips": trips.listing(request.service, request.now, past)}


@route("GET", r"/trips/(\d{1,15})", MEMBER)
def show_trip(request, trip_id):
    return 200, trips.detail(request.service, request.caller, trip_id, request.now)


@route("PATCH", r"/trips/(\d{1,15})", ORGANISER)
def change_trip(request, trip_id):
    trips.change(request.service, request.caller, trip_id, request.body, request.now)
    return 200, {}


@route("POST", r"/trips/(\d{1,15})/cancel", ORGANISER)
def cancel_trip(request, trip_id):
    trips.cancel(request.service, request.caller, trip_id, request.now)
    return 200, {}


@route("POST", r"/trips/(\d{1,15})/signup", MEMBER)
def signup(request, trip_id):
    return 200, bookings.signup(
        request.service, request.caller, trip_id, request.body, request.now)


@route("POST", r"/trips/(\d{1,15})/dropout", MEMBER)
def dropout(request, trip_id):
    return 200, bookings.dropout(
        request.service, request.caller, trip_id, request.body, request.now)


@route("POST", r"/trips/(\d{1,15})/accept", MEMBER)
def accept(request, trip_id):
    return 200, bookings.accept(
        request.service, request.caller, trip_id, request.body, request.now)


@route("GET", r"/export", ORGANISER)
def export(request):
    return 200, portability.export(request.service)


@route("GET", r"/log", ORGANISER)
def show_log(request):
    rows = request.service.db.all("SELECT * FROM log ORDER BY id")
    return 200, {"log": [
        {"at": request.service.iso(r["at"]), "by": r["by_email"], "action": r["action"],
         "member": r["member_email"], "trip_id": r["trip_id"]} for r in rows]}


@route("GET", r"/mail/failures", ORGANISER)
def mail_failures(request):
    rows = request.service.db.all("SELECT * FROM mail WHERE status = 'failed' ORDER BY id")
    return 200, {"failures": [
        {**redact(json.loads(r["message"])), "id": r["id"], "error": r["error"],
         "at": request.service.iso(r["at"])} for r in rows]}


class App:
    def __init__(self, service, auth_method, postman):
        self.service = service
        self.auth = auth_method
        self.postman = postman

    def tick(self):
        """Do whatever has become due, then send any mail."""
        with self.service.db.transaction():
            timers.run_due(self.service, self.service.clock.now())
        self.postman.flush()

    def handle(self, method, target, headers, raw_body=b""):
        """Answer one call. `headers` has lower-case names. Returns (status, body)."""
        try:
            reply = self._handle(method, target, headers, raw_body)
        except Refused as refusal:
            reply = refusal.status, {"message": refusal.message}
        except Exception:
            logging.exception("Error while handling %s", method)
            reply = 500, {"message": "Sorry, something went wrong on our side."}
        try:
            self.postman.flush()
        except Exception:
            logging.exception("Sending mail failed")
        return reply

    def _handle(self, method, target, headers, raw_body):
        url = urlsplit(target)
        path = url.path.rstrip("/") or "/"
        matches = [(m, access, handler, found) for m, pattern, access, handler in ROUTES
                   if (found := pattern.fullmatch(path))]
        if not matches:
            raise Refused(404, "Sorry, there is nothing at that address.")
        match = next((m for m in matches if m[0] == method), None)
        if not match:
            raise Refused(405, "Sorry, that cannot be done at this address.")
        _, access, handler, found = match
        if handler is health:
            return health(None)

        db = self.service.db
        with db.lock:
            now = self.service.clock.now()
            # Catch up first, so the call sees the trips as they are at this moment.
            # Its own transaction: it must stand even if the call is refused.
            with db.transaction():
                timers.run_due(self.service, now)
            with db.transaction():
                request = Request(self, {}, parse_qs(url.query), now)
                if access != PUBLIC:
                    request.caller = self.auth.caller(self.service, headers, now)
                    if access == ORGANISER and not request.caller["organiser"]:
                        raise Refused(403, "Sorry, only an organiser can do that.")
                request.body = _read_body(raw_body)
                return handler(request, *(int(part) for part in found.groups()))


def _read_body(raw_body):
    if not raw_body.strip():
        return {}
    try:
        body = json.loads(raw_body)
    except (ValueError, RecursionError):
        body = None
    if not isinstance(body, dict):
        raise Refused(400, "Sorry, we could not understand that request.")
    return body
