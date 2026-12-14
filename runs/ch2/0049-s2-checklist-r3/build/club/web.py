"""HTTP and JSON: routing, who may call what, and error replies."""
import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, members, trips
from .errors import Refused, invalid

MAX_BODY = 64 * 1024
ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"


class Request:
    def __init__(self, user, body, query, item_id):
        self.user, self.body, self.query, self.id = user, body, query, item_id


def _on_trip(action):
    return lambda tx, r: action(tx, r.user, trips.get(tx, r.id), r.body)


def _include_past(query):
    return query.get("include_past", [""])[-1].lower() in ("1", "true", "yes")


# (method, path, who, status on success, handler)
ROUTES = [
    ("GET", "/health", ANYONE, 200, lambda tx, r: {"ok": True}),
    ("POST", "/login/request", ANYONE, 200, lambda tx, r: auth.request_link(tx, r.body)),
    ("POST", "/login", ANYONE, 200, lambda tx, r: auth.log_in(tx, r.body)),
    ("GET", "/members", ORGANISER, 200, lambda tx, r: members.list_all(tx)),
    ("POST", "/members", ORGANISER, 201, lambda tx, r: members.create(tx, r.body)),
    ("PATCH", "/members/{id}", MEMBER, 200, lambda tx, r: members.update(tx, r.user, r.id, r.body)),
    ("DELETE", "/members/{id}", ORGANISER, 200, lambda tx, r: members.remove(tx, r.user, r.id)),
    ("GET", "/trips", MEMBER, 200, lambda tx, r: trips.list_all(tx, r.user, _include_past(r.query))),
    ("POST", "/trips", ORGANISER, 201, lambda tx, r: trips.create(tx, r.user, r.body)),
    ("GET", "/trips/{id}", MEMBER, 200, lambda tx, r: trips.show(tx, r.user, r.id)),
    ("PATCH", "/trips/{id}", ORGANISER, 200, lambda tx, r: trips.update(tx, r.id, r.body)),
    ("POST", "/trips/{id}/cancel", ORGANISER, 200, lambda tx, r: trips.cancel(tx, r.id)),
    ("POST", "/trips/{id}/signup", MEMBER, 200, _on_trip(bookings.sign_up)),
    ("POST", "/trips/{id}/dropout", MEMBER, 200, _on_trip(bookings.drop_out)),
    ("POST", "/trips/{id}/accept", MEMBER, 200, _on_trip(bookings.accept)),
]
PATTERNS = [(re.compile(path.replace("{id}", r"([0-9]{1,18})")), method, rest)
            for method, path, *rest in ROUTES]


def _route(method, path):
    path_exists = False
    for pattern, route_method, rest in PATTERNS:
        match = pattern.fullmatch(path)
        if match:
            path_exists = True
            if route_method == method:
                return rest, int(match[1]) if match.groups() else None
    if path_exists:
        raise Refused("That method is not allowed here.", 405)
    raise Refused("Not found.", 404)


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # seconds; drops clients that stall

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise invalid("Bad Content-Length")
        if not 0 <= length <= MAX_BODY:
            raise Refused("The request is too large.", 413)
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise invalid("The request body must be JSON")
        if not isinstance(body, dict):
            raise invalid("The request body must be a JSON object")
        return body

    def _handle(self):
        try:
            url = urlsplit(self.path)
            (who, status, handler), item_id = _route(self.command, url.path)
            body = self._body()
            scheme, _, session = self.headers.get("Authorization", "").partition(" ")
            with self.server.app.transaction() as tx:
                user = None
                if who != ANYONE:
                    user = auth.member_for_session(tx, session.strip() if scheme.lower() == "bearer" else "")
                    if who == ORGANISER and not user["organiser"]:
                        raise Refused("Only organisers can do that.", 403)
                result = handler(tx, Request(user, body, parse_qs(url.query), item_id))
            self._reply(status, result)
        except Refused as error:
            self._reply(error.status, {"error": str(error)})
        except Exception:
            logging.exception("Request failed")
            self._reply(500, {"error": "Something went wrong."})

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _handle

    def _reply(self, status, data):
        payload = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def send_error(self, code, message=None, explain=None):
        """Errors raised by the standard library are JSON too."""
        self.close_connection = True
        self._reply(code, {"error": message or "Bad request"})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64


def make_server(app, port):
    server = Server(("127.0.0.1", port), Handler)
    server.app = app
    return server
