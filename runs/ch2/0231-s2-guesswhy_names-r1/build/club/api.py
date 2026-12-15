"""The HTTP layer: routes, JSON in and out, and the mapping of failures to replies."""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .errors import ApiError, bad_request, forbidden, not_found
from .members import member_view

log = logging.getLogger("club")
PUBLIC, MEMBER, ORGANISER = "public", "member", "organiser"
MAX_BODY = 1_000_000
SERVER_ERROR = {"message": "Something went wrong on our side."}


class Request:
    def __init__(self, body, query, params, actor, header):
        self.body, self.query, self.params, self.actor, self.header = body, query, params, actor, header

    @property
    def id(self):
        return int(self.params["id"])


class Api:
    """Maps (method, path) to a service call. Each call runs in one transaction."""

    def __init__(self, app):
        self.app = app
        a = app
        self.routes = [
            ("GET", "/health", PUBLIC, lambda r: (200, {"ok": True})),
            ("POST", "/login/request", PUBLIC, self._login_request),
            ("POST", "/login", PUBLIC, lambda r: (200, a.auth.log_in(r.body))),
            ("POST", "/logout", MEMBER, self._logout),
            ("GET", "/members", ORGANISER, lambda r: (200, {"members": a.members.list()})),
            ("POST", "/members", ORGANISER, lambda r: (201, {"id": a.members.add(r.actor, r.body)})),
            ("PATCH", "/members/{id}", ORGANISER, lambda r: (200, a.members.change(r.actor, r.id, r.body))),
            ("DELETE", "/members/{id}", ORGANISER, self._remove_member),
            ("GET", "/trips", MEMBER, lambda r: (200, {"trips": a.trips.list(
                r.actor, r.query.get("include_past", [""])[0].lower() in ("true", "1", "yes"))})),
            ("POST", "/trips", ORGANISER, lambda r: (201, {"id": a.trips.create(r.actor, r.body)})),
            ("GET", "/trips/{id}", MEMBER, lambda r: (200, a.trips.get(r.actor, r.id))),
            ("PATCH", "/trips/{id}", ORGANISER, lambda r: (200, a.trips.change(r.actor, r.id, r.body))),
            ("POST", "/trips/{id}/cancel", ORGANISER, lambda r: (200, a.trips.cancel(r.actor, r.id, r.body))),
            ("POST", "/trips/{id}/signup", MEMBER, lambda r: (200, a.trips.signup(r.actor, r.id, r.body))),
            ("POST", "/trips/{id}/dropout", MEMBER, lambda r: (200, a.trips.dropout(r.actor, r.id, r.body))),
            ("POST", "/trips/{id}/accept", MEMBER, lambda r: (200, a.trips.accept(r.actor, r.id, r.body))),
            ("GET", "/log", ORGANISER, lambda r: (200, {"log": a.log_entries(r.query)})),
            ("GET", "/mail/failures", ORGANISER, lambda r: (200, {"failures": a.mailer.failures()})),
        ]
        self.routes = [(m, re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>\\d+)", p) + "$"), level, fn)
                       for m, p, level, fn in self.routes]

    def _login_request(self, request):
        self.app.auth.request_link(request.body)
        return 200, {"ok": True}

    def _logout(self, request):
        self.app.auth.log_out(request.header)
        return 200, {}

    def _remove_member(self, request):
        self.app.members.remove(request.actor, request.id)
        return 200, {}

    def handle(self, method, raw_path, header, raw_body):
        """Returns (status, payload). Never raises."""
        try:
            return self._handle(method, raw_path, header, raw_body)
        except ApiError as refusal:
            return refusal.status, {"message": refusal.message}
        except Exception:
            log.exception("unexpected failure on %s %s", method, raw_path)
            return 500, dict(SERVER_ERROR)

    def _handle(self, method, raw_path, header, raw_body):
        parts = urlsplit(raw_path)
        route, params = self._match(method, parts.path)
        level, function = route
        write = method != "GET"
        with self.app.store.transaction(write=write):
            actor = None
            if level != PUBLIC:
                actor = self.app.auth.authenticate(header)
                if level == ORGANISER and not actor["organiser"]:
                    raise forbidden("Only an organiser can do this.")
            request = Request(self._json(raw_body), parse_qs(parts.query), params, actor, header)
            result = function(request)
            if write:
                self.app.after_change()
            return result

    def _match(self, method, path):
        path_known = False
        for route_method, pattern, level, function in self.routes:
            found = pattern.match(path)
            if found:
                path_known = True
                if route_method == method:
                    return (level, function), found.groupdict()
        if path_known:
            raise ApiError(405, "That action isn't available on this address.")
        raise not_found("There is nothing at this address.")

    @staticmethod
    def _json(raw):
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except ValueError:
            raise bad_request("The request body must be valid JSON.")
        if not isinstance(body, dict):
            raise bad_request("The request body must be a JSON object.")
        return body


def make_handler(api):
    class Handler(BaseHTTPRequestHandler):
        def _serve(self):
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                status, payload = 413, {"message": "That request is too large."}
            else:
                raw = self.rfile.read(length).decode("utf-8", "replace") if length else ""
                status, payload = api.handle(self.command, self.path, self.headers.get("Authorization"), raw)
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PATCH = do_DELETE = _serve

        def log_message(self, *args):
            pass

    return Handler


def make_server(api, port):
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(api))
    server.daemon_threads = True
    return server
