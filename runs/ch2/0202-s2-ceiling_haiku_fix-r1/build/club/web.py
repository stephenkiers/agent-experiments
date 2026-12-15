"""The HTTP layer: routes, JSON in and out, and the refusal format.

Every reply is JSON. A refusal is a 4xx (or 500) status with `{"message": "..."}`.
Each request runs under the club's lock, with the time-based rules brought up to
date before and after it, so the club is never seen half-changed.
"""

import json
import re
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .config import ConfigError
from .errors import ApiError

TICK_SECONDS = 0.5   # how often timed work (reminders, offers that lapse) is checked
WRITE_METHODS = ("POST", "PATCH")


def _route(method, path, handler, status=200, member=True):
    """`handler(club, who, params, query, body)` returns the reply body.

    `{name}` in the path is a number, passed to the handler as an int.
    `member=False` means the call needs no login. Every other call is made by
    a signed-in member, and organiser-only calls check that themselves.
    """
    pattern = re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[0-9]+)", path) + "$")
    return {"method": method, "pattern": pattern, "handler": handler, "status": status, "member": member}


def _flag(query, name):
    return query.get(name, [""])[0].strip().lower() in ("1", "true", "yes")


ROUTES = [
    _route("GET", "/health", lambda c, who, p, q, b: {"ok": True}, member=False),
    _route("POST", "/login/request", lambda c, who, p, q, b: c.request_login(b.get("email")), member=False),
    _route("POST", "/login", lambda c, who, p, q, b: c.redeem_login(b.get("token")), member=False),
    _route("POST", "/members", lambda c, who, p, q, b: c.add_member(who, b), status=201),
    _route("DELETE", "/members/{id}", lambda c, who, p, q, b: c.remove_member(who, p["id"])),
    _route("POST", "/trips", lambda c, who, p, q, b: c.create_trip(who, b), status=201),
    _route("GET", "/trips", lambda c, who, p, q, b: c.list_trips(who, _flag(q, "include_past"))),
    _route("GET", "/trips/{id}", lambda c, who, p, q, b: c.trip_detail(who, p["id"])),
    _route("PATCH", "/trips/{id}", lambda c, who, p, q, b: c.update_trip(who, p["id"], b)),
    _route("POST", "/trips/{id}/cancel", lambda c, who, p, q, b: c.cancel_trip(who, p["id"])),
    _route("POST", "/trips/{id}/signup", lambda c, who, p, q, b: c.signup(who, p["id"], b)),
    _route("POST", "/trips/{id}/dropout", lambda c, who, p, q, b: c.dropout(who, p["id"], b)),
    _route("POST", "/trips/{id}/accept", lambda c, who, p, q, b: c.accept(who, p["id"])),
    _route("GET", "/export", lambda c, who, p, q, b: c.export(who)),
    _route("GET", "/log", lambda c, who, p, q, b: c.read_log(who)),
    _route("GET", "/mail/failures", lambda c, who, p, q, b: c.mail_failures(who)),
]


def _match(method, path):
    """Return (route, params, allowed_methods) for a request."""
    allowed = []
    for route in ROUTES:
        found = route["pattern"].match(path)
        if not found:
            continue
        if route["method"] == method:
            params = {name: int(value) for name, value in found.groupdict().items()}
            return route, params, allowed
        allowed.append(route["method"])
    return None, None, allowed


def _parse_body(raw):
    if not raw.strip():
        return {}
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise ApiError(400, "The request body must be valid JSON.")
    if not isinstance(value, dict):
        raise ApiError(400, "The request body must be a JSON object, written in curly braces.")
    return value


def _bearer(headers):
    value = headers.get("Authorization") or ""
    if value.startswith("Bearer "):
        return value[len("Bearer "):].strip()
    return None


def respond(club, method, target, headers, raw):
    """Handle one request. Returns (status, body)."""
    url = urlsplit(target)
    path = url.path.rstrip("/") or "/"
    route, params, allowed = _match(method, path)
    if route is None:
        if allowed:
            return 405, {"message": "That kind of request is not accepted at this address."}
        return 404, {"message": "There is no such address on this server."}

    query = parse_qs(url.query)
    try:
        with club.lock:
            club.settle()
            try:
                who = None
                if route["member"]:
                    who = club.authenticate(_bearer(headers), headers.get("X-Member-Email"))
                body = _parse_body(raw) if method in WRITE_METHODS else {}
                payload = route["handler"](club, who, params, query, body)
            finally:
                club.settle()
        return route["status"], payload
    except ApiError as error:
        return error.status, {"message": error.message}
    except Exception:
        traceback.print_exc()
        return 500, {"message": "Something went wrong on the server. Please try again in a moment."}


def make_handler(club):
    class Handler(BaseHTTPRequestHandler):
        server_version = "ClubTrips"
        sys_version = ""

        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

        def do_PATCH(self):
            self._dispatch("PATCH")

        def do_DELETE(self):
            self._dispatch("DELETE")

        def log_message(self, format, *args):
            pass  # keep the console quiet; failures are printed with their traceback

        def _dispatch(self, method):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            raw = self.rfile.read(length) if length > 0 else b""
            status, payload = respond(club, method, self.path, self.headers, raw)
            data = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return Handler


def _start_timed_work(club):
    def run():
        while True:
            time.sleep(TICK_SECONDS)
            try:
                with club.lock:
                    club.settle()
            except Exception:
                traceback.print_exc()

    threading.Thread(target=run, name="timed-work", daemon=True).start()


def serve(club, port):
    """Listen on 127.0.0.1:port until the process stops."""
    with club.lock:
        club.settle()
    try:
        httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(club))
    except OSError as error:
        raise ConfigError(f"The server could not listen on port {port}: {error.strerror}.")
    _start_timed_work(club)
    httpd.serve_forever()
