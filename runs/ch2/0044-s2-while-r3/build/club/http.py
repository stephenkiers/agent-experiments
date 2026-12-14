"""JSON over HTTP: routing, who may call what, and error replies."""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlsplit

from . import members, trips
from .errors import Refused

log = logging.getLogger("club")

MAX_BODY = 64 * 1024
ANYONE, MEMBER, ORGANISER = range(3)  # who may call a route


def _route(method, path, who, handler, status=200):
    return method, re.compile(path.replace("{id}", r"(\d{1,19})")), who, handler, status


# Each handler gets (app, request). `request` has user, body, ids and query.
ROUTES = [
    _route("GET", "/health", ANYONE, lambda app, r: {}),
    _route("POST", "/login/request", ANYONE, lambda app, r: members.request_login(app, r.body)),
    _route("POST", "/login", ANYONE, lambda app, r: members.log_in(app, r.body)),
    _route("GET", "/members", ORGANISER, lambda app, r: members.listing(app)),
    _route("POST", "/members", ORGANISER, lambda app, r: members.add(app, r.body), 201),
    _route("PATCH", "/members/{id}", ORGANISER,
           lambda app, r: members.change(app, r.ids[0], r.body)),
    _route("DELETE", "/members/{id}", ORGANISER, lambda app, r: members.remove(app, r.ids[0])),
    _route("GET", "/trips", MEMBER,
           lambda app, r: trips.listing(app, r.user, r.query.get("past") == ["true"])),
    _route("POST", "/trips", ORGANISER, lambda app, r: trips.create(app, r.body), 201),
    _route("GET", "/trips/{id}", MEMBER, lambda app, r: trips.show(app, r.user, r.ids[0])),
    _route("PATCH", "/trips/{id}", ORGANISER,
           lambda app, r: trips.change(app, r.ids[0], r.body)),
    _route("POST", "/trips/{id}/cancel", ORGANISER, lambda app, r: trips.cancel(app, r.ids[0])),
    _route("POST", "/trips/{id}/signup", MEMBER,
           lambda app, r: trips.sign_up(app, r.user, r.ids[0], r.body)),
    _route("POST", "/trips/{id}/dropout", MEMBER,
           lambda app, r: trips.drop_out(app, r.user, r.ids[0], r.body)),
    _route("POST", "/trips/{id}/accept", MEMBER,
           lambda app, r: trips.accept(app, r.user, r.ids[0], r.body)),
]


class Request:
    def __init__(self, ids, query, body):
        self.ids = ids
        self.query = query
        self.body = body
        self.user = None


class Handler(BaseHTTPRequestHandler):
    app = None     # set by server.py
    timeout = 30   # seconds a slow client may hold its thread

    def do_GET(self):
        self._handle()

    do_POST = do_PATCH = do_DELETE = do_GET

    def _handle(self):
        try:
            status, reply = self._dispatch()
        except Refused as refused:
            status, reply = refused.status, {"error": refused.message}
        except Exception:
            log.exception("error handling %s %s", self.command, urlsplit(self.path).path)
            status, reply = 500, {"error": "Something went wrong."}
        self._send(status, reply)

    def _dispatch(self):
        url = urlsplit(self.path)
        body = self._read_body()
        for method, pattern, who, handler, status in ROUTES:
            match = pattern.fullmatch(url.path)
            if method != self.command or not match:
                continue
            request = Request([int(i) for i in match.groups()], parse_qs(url.query), body)
            with self.app.work() as app:
                if who != ANYONE:
                    request.user = members.for_session(app, self._session())
                if who == ORGANISER and not request.user["organiser"]:
                    raise Refused(403, "Only organisers can do that.")
                return status, handler(app, request)
        raise Refused(404, "There is nothing here.")

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            raise Refused(400, "The request body is too large or its length is wrong.")
        data = self.rfile.read(length)
        if not data.strip():
            return {}
        try:
            body = json.loads(data)
        except (ValueError, RecursionError):
            raise Refused(400, "The request body is not JSON.") from None
        if not isinstance(body, dict):
            raise Refused(400, "The request body must be a JSON object.")
        return body

    def _session(self):
        scheme, _, session = (self.headers.get("Authorization") or "").partition(" ")
        if scheme.lower() != "bearer" or not session.strip():
            raise Refused(401, "Please log in.")
        return session.strip()

    def _send(self, status, reply):
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """Errors raised by the standard library are JSON too."""
        self._send(code, {"error": message or "Bad request."})

    def log_message(self, format, *args):
        pass  # request lines could carry secrets, and aren't needed
