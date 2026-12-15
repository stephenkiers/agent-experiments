"""HTTP layer: routing, JSON bodies and error replies. The club's rules live in service.py."""

import json
import logging
import re
from collections import namedtuple
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlsplit

from .errors import ApiError

log = logging.getLogger("club")

MAX_BODY_BYTES = 1_000_000

PUBLIC, MEMBER, ORGANISER = "public", "member", "organiser"

Route = namedtuple("Route", "method pattern auth status handler")
Call = namedtuple("Call", "club viewer token body query args")


def _past_flag(query):
    return query.get("past", ["false"])[0].lower() in ("true", "1", "yes")


# Each route: method, path pattern, who may call it, success status, and the handler.
# Handlers receive a Call and return the reply dict.
ROUTES = (
    Route("GET", "/health", PUBLIC, 200, lambda c: {}),
    Route("POST", "/login/request", PUBLIC, 200, lambda c: c.club.request_login(c.body)),
    Route("POST", "/login", PUBLIC, 200, lambda c: c.club.login(c.body)),
    Route("POST", "/logout", MEMBER, 200, lambda c: c.club.logout(c.token)),
    Route("POST", "/logout/all", MEMBER, 200, lambda c: c.club.logout_all(c.viewer)),
    Route("GET", "/me", MEMBER, 200, lambda c: c.club.me(c.viewer)),

    Route("GET", "/members", ORGANISER, 200, lambda c: c.club.list_members()),
    Route("POST", "/members", ORGANISER, 201, lambda c: c.club.add_member(c.viewer, c.body)),
    Route("PATCH", r"/members/(\d+)", MEMBER, 200,
          lambda c: c.club.change_member(c.viewer, int(c.args[0]), c.body)),
    Route("DELETE", r"/members/(\d+)", ORGANISER, 200,
          lambda c: c.club.remove_member(c.viewer, int(c.args[0]))),
    Route("POST", r"/members/(\d+)/erase", ORGANISER, 200,
          lambda c: c.club.erase_member(c.viewer, int(c.args[0]))),

    Route("GET", "/trips", MEMBER, 200, lambda c: c.club.list_trips(c.viewer, _past_flag(c.query))),
    Route("POST", "/trips", ORGANISER, 201, lambda c: c.club.create_trip(c.viewer, c.body)),
    Route("GET", r"/trips/(\d+)", MEMBER, 200, lambda c: c.club.get_trip(c.viewer, int(c.args[0]))),
    Route("PATCH", r"/trips/(\d+)", ORGANISER, 200,
          lambda c: c.club.change_trip(c.viewer, int(c.args[0]), c.body)),
    Route("POST", r"/trips/(\d+)/cancel", ORGANISER, 200,
          lambda c: c.club.cancel_trip(c.viewer, int(c.args[0]), c.body)),
    Route("POST", r"/trips/(\d+)/signup", MEMBER, 200,
          lambda c: c.club.signup(c.viewer, int(c.args[0]), c.body)),
    Route("POST", r"/trips/(\d+)/dropout", MEMBER, 200,
          lambda c: c.club.dropout(c.viewer, int(c.args[0]), c.body)),
    Route("POST", r"/trips/(\d+)/accept", MEMBER, 200,
          lambda c: c.club.accept(c.viewer, int(c.args[0]), c.body)),

    Route("GET", "/log", ORGANISER, 200, lambda c: c.club.get_log()),
    Route("GET", "/mail/failures", ORGANISER, 200, lambda c: c.club.mail_failures()),
)


def handle(club, method, target, authorization, raw_body):
    """Serve one request. Returns (status, reply dict). Never raises."""
    url = urlsplit(target)
    path = url.path.rstrip("/") or "/"
    try:
        return _dispatch(club, method, path, parse_qs(url.query), authorization, raw_body)
    except ApiError as exc:
        return exc.status, {"error": exc.code, "message": exc.message}
    except Exception:
        log.exception("Unexpected error handling %s %s", method, path)
        return 500, {"error": "server_error", "message": "Something went wrong. The error has been logged."}


def _dispatch(club, method, path, query, authorization, raw_body):
    for route in ROUTES:
        match = re.fullmatch(route.pattern, path)
        if match is None or route.method != method:
            continue
        token = _bearer_token(authorization)
        viewer = None
        if route.auth != PUBLIC:
            viewer = club.authenticate(token)
            if route.auth == ORGANISER and not viewer.organiser:
                raise ApiError("not_allowed", "Only organisers can do that.")
        body = _json_body(raw_body) if method in ("POST", "PATCH") else {}
        call = Call(club, viewer, token, body, query, match.groups())
        return route.status, route.handler(call) or {}
    raise ApiError("not_found", "There is no such address.")


def _bearer_token(header):
    if not header:
        return None
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def _json_body(raw):
    if not raw or not raw.strip():
        return {}
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise ApiError("bad_request", "The request body must be JSON.") from exc
    if not isinstance(value, dict):
        raise ApiError("bad_request", "The request body must be a JSON object, such as {}.")
    return value


def make_handler(club):
    """Build the request handler class that serves `club`."""

    class Handler(BaseHTTPRequestHandler):
        server_version = "ClubTrips"
        sys_version = ""

        def _respond(self):
            try:
                length = max(0, int(self.headers.get("Content-Length") or 0))
            except ValueError:
                length = 0
            if length > MAX_BODY_BYTES:
                status, reply = 400, {"error": "bad_request", "message": "The request is too large."}
            else:
                raw = self.rfile.read(length) if length else b""
                status, reply = handle(club, self.command, self.path, self.headers.get("Authorization"), raw)
            payload = json.dumps(reply).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        do_GET = do_POST = do_PATCH = do_DELETE = _respond

        def log_message(self, format, *args):  # keep the console quiet; errors go to error.log
            return

    return Handler
