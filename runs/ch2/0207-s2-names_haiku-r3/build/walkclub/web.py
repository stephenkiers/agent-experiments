"""HTTP: turns each request into a call on the Club, and each result into JSON."""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .errors import ApiError

log = logging.getLogger("walkclub.http")


class Request:
    """One request, as far as the handlers need it."""

    def __init__(self, query, headers, raw, groups):
        self.query = query
        self.headers = headers
        self._raw = raw
        self._groups = groups
        self.actor = None  # the logged-in member, for routes that need a login

    def json(self):
        """The body as a JSON object. An empty body is an empty object."""
        if not self._raw.strip():
            return {}
        try:
            data = json.loads(self._raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ApiError(400, "bad_json", "The request body must be JSON.")
        if not isinstance(data, dict):
            raise ApiError(400, "bad_json", "The request body must be a JSON object.")
        return data

    def authorization(self):
        return self.headers.get("Authorization")

    def number(self):
        """The number in the address, e.g. the 7 in /trips/7."""
        return int(self._groups[0])

    def flag(self, name):
        values = self.query.get(name)
        return bool(values) and values[0].lower() in ("1", "true", "yes")


class Api:
    """Maps a method and path to a handler, and turns refusals into replies."""

    def __init__(self, club):
        self._club = club
        self._routes = self._build(club)

    @staticmethod
    def _build(c):
        # (method, path pattern, needs a login, handler returning (status, body))
        table = [
            ("GET", r"/health", False, lambda q: (200, {"status": "ok"})),
            ("POST", r"/login/request", False, lambda q: (200, c.request_login(q.json()))),
            ("POST", r"/login", False, lambda q: (200, c.login(q.json()))),
            ("POST", r"/logout", True, lambda q: (200, c.logout(q.authorization()))),
            ("POST", r"/logout/all", True, lambda q: (200, c.logout_all(q.actor))),
            ("GET", r"/members", True, lambda q: (200, c.list_members(q.actor))),
            ("POST", r"/members", True, lambda q: (201, c.create_member(q.actor, q.json()))),
            ("PATCH", r"/members/(\d+)", True, lambda q: (200, c.update_member(q.actor, q.number(), q.json()))),
            ("DELETE", r"/members/(\d+)", True, lambda q: (200, c.delete_member(q.actor, q.number()))),
            ("GET", r"/trips", True, lambda q: (200, c.list_trips(q.actor, past=q.flag("past")))),
            ("POST", r"/trips", True, lambda q: (201, c.create_trip(q.actor, q.json()))),
            ("GET", r"/trips/(\d+)", True, lambda q: (200, c.get_trip(q.actor, q.number()))),
            ("PATCH", r"/trips/(\d+)", True, lambda q: (200, c.update_trip(q.actor, q.number(), q.json()))),
            ("POST", r"/trips/(\d+)/cancel", True, lambda q: (200, c.cancel_trip(q.actor, q.number()))),
            ("POST", r"/trips/(\d+)/signup", True, lambda q: (200, c.signup(q.actor, q.number(), q.json()))),
            ("POST", r"/trips/(\d+)/dropout", True, lambda q: (200, c.dropout(q.actor, q.number(), q.json()))),
            ("POST", r"/trips/(\d+)/accept", True, lambda q: (200, c.accept(q.actor, q.number()))),
            ("DELETE", r"/trips/(\d+)/guest", True, lambda q: (200, c.remove_guest(q.actor, q.number(), q.json()))),
            ("GET", r"/log", True, lambda q: (200, c.read_log(q.actor))),
            ("GET", r"/mail/failures", True, lambda q: (200, c.mail_failures(q.actor))),
        ]
        return [(method, re.compile(pattern), auth, handler) for method, pattern, auth, handler in table]

    def dispatch(self, method, path, query, headers, raw):
        allowed = []
        try:
            for route_method, pattern, needs_login, handler in self._routes:
                match = pattern.fullmatch(path)
                if match is None:
                    continue
                if route_method != method:
                    allowed.append(route_method)
                    continue
                request = Request(query, headers, raw, match.groups())
                if needs_login:
                    request.actor = self._club.authenticate(request.authorization())
                return handler(request)
            if allowed:
                raise ApiError(405, "method_not_allowed",
                               f"That address only accepts {', '.join(sorted(set(allowed)))}.")
            raise ApiError(404, "not_found", "There is no such address.")
        except ApiError as error:
            return error.status, {"error": error.code, "message": error.message}
        except Exception:
            log.exception("Unhandled error handling %s %s", method, path)
            return 500, {"error": "server_error",
                         "message": "Something went wrong on the server. It has been logged for whoever runs it."}


class Handler(BaseHTTPRequestHandler):
    server_version = "WalkClub"
    sys_version = ""

    def do_GET(self):
        self._respond()

    def do_POST(self):
        self._respond()

    def do_PATCH(self):
        self._respond()

    def do_DELETE(self):
        self._respond()

    def _respond(self):
        url = urlsplit(self.path)
        path = url.path.rstrip("/") or "/"
        status, body = self.server.api.dispatch(
            self.command, path, parse_qs(url.query), self.headers, self._read_body())
        payload = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return b""
        return self.rfile.read(length) if length > 0 else b""

    def log_message(self, fmt, *args):
        log.debug(fmt, *args)


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, api):
        super().__init__(address, Handler)
        self.api = api
