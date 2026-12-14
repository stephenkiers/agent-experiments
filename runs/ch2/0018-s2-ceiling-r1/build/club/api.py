"""JSON over HTTP: which call does what, and who may make it."""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import clock, members, transfer, trips, views
from .errors import Refusal

MAX_BODY = 64 * 1024


def _failures(app, state, now, actor):
    shown = [dict(f, at=app.config.show(clock.parse(f["at"]))) for f in state["mail_failures"]]
    return 200, {"failures": shown}


def _log(app, state, now, actor):
    return 200, {"log": [dict(e, at=app.config.show(clock.parse(e["at"]))) for e in state["log"]]}


ANYONE, ORGANISER = "member", "organiser"
ID = r"(\d{1,12})"
BODY, QUERY = "body", "query"

# method, path, who, handler, what else the handler is given
ROUTES = [
    ("POST", "/members", ORGANISER, members.add, BODY),
    ("GET", "/members", ORGANISER, members.listing, None),
    ("DELETE", f"/members/{ID}", ORGANISER, members.remove, None),
    ("POST", "/trips", ORGANISER, trips.create, BODY),
    ("PATCH", f"/trips/{ID}", ORGANISER, trips.change, BODY),
    ("POST", f"/trips/{ID}/cancel", ORGANISER, trips.cancel, None),
    ("GET", "/trips", ANYONE, views.listing, QUERY),
    ("GET", f"/trips/{ID}", ANYONE, views.detail, None),
    ("POST", f"/trips/{ID}/signup", ANYONE, trips.signup, BODY),
    ("POST", f"/trips/{ID}/dropout", ANYONE, trips.dropout, BODY),
    ("POST", f"/trips/{ID}/accept", ANYONE, trips.accept, BODY),
    ("GET", "/log", ORGANISER, _log, None),
    ("GET", "/mail/failures", ORGANISER, _failures, None),
    ("GET", "/export", ORGANISER, transfer.export, None),
]


def _json_body(raw):
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        body = None
    if not isinstance(body, dict):
        raise Refusal(400, "We could not understand what was sent.")
    return body


def handle(app, method, target, headers, raw):
    """Answer one request. `headers` has lower-case names. Returns (status, reply)."""
    url = urlsplit(target)
    path = url.path.rstrip("/") or "/"
    if method == "GET" and path == "/health":
        return 200, {"status": "ok"}
    if method == "POST" and path == "/login/request":
        body = _json_body(raw)
        return app.run(lambda state, now: app.auth.request_link(app, state, now, body))
    if method == "POST" and path == "/login":
        body = _json_body(raw)
        return app.run(lambda state, now: app.auth.login(state, now, body))

    path_known = False
    for route_method, pattern, who, handler, wants in ROUTES:
        match = re.fullmatch(pattern, path)
        if not match:
            continue
        path_known = True
        if route_method != method:
            continue
        arguments = [int(part) for part in match.groups()]

        def work(state, now):
            actor = app.auth.identify(state, now, headers)
            if who == ORGANISER and not actor["organiser"]:
                raise Refusal(403, "Only organisers can do that.")
            extra = list(arguments)
            if wants == BODY:
                extra.append(_json_body(raw))
            elif wants == QUERY:
                extra.append(parse_qs(url.query))
            return handler(app, state, now, actor, *extra)

        return app.run(work)
    if path_known:
        raise Refusal(405, "That cannot be done in this way.")
    raise Refusal(404, "We could not find what you asked for.")


class Handler(BaseHTTPRequestHandler):
    server_version = "WalkingClub"
    timeout = 30  # a stalled connection must not hold a thread for ever

    def _serve(self):
        try:
            headers = {k.lower(): v for k, v in self.headers.items()}
            status, reply = handle(self.server.app, self.command, self.path,
                                   headers, self._read_body())
        except Refusal as refusal:
            status, reply = refusal.status, {"message": refusal.message}
        except Exception:
            logging.exception("Request failed: %s %s", self.command, self.path)
            status, reply = 500, {"message": "Something went wrong on our side. Please try again."}
        self._reply(status, reply)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _serve

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            raise Refusal(413, "What was sent is too large to accept.")
        return self.rfile.read(length)

    def _reply(self, status, reply):
        data = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """The library's own refusals (bad request line and so on), as JSON."""
        self.close_connection = True
        self._reply(code, {"message": "We could not understand that request."})

    def log_message(self, format, *args):
        pass  # request lines are noise, and may hold personal details


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128  # many people press "sign up" at once

    def __init__(self, port, app):
        self.app = app
        super().__init__(("127.0.0.1", port), Handler)
