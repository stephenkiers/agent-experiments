"""HTTP: routing, reading requests and writing replies."""
import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

from . import claims, export, members, settings
from .common import Refused

MAX_BODY = 64 * 1024
ID = r"([0-9]{1,12})"


def health(request):
    return 200, {"status": "ok"}


def categories(request):
    return 200, {"categories": request.categories}


# (method, path, handler, needs a session)
ROUTES = [(method, re.compile(path), handler, private) for method, path, handler, private in [
    ("GET", "/health", health, False),
    ("POST", "/login/request", members.request_login, False),
    ("POST", "/login", members.login, False),
    ("POST", "/logout", members.logout, True),
    ("GET", "/members", members.list_all, True),
    ("POST", "/members", members.add, True),
    ("PATCH", f"/members/{ID}", members.update, True),
    ("DELETE", f"/members/{ID}", members.remove, True),
    ("GET", "/claims", claims.list_visible, True),
    ("POST", "/claims", claims.submit, True),
    ("GET", f"/claims/{ID}", claims.show, True),
    ("POST", f"/claims/{ID}/approve", claims.approve, True),
    ("POST", f"/claims/{ID}/reject", claims.reject, True),
    ("POST", f"/claims/{ID}/paid", claims.mark_paid, True),
    ("POST", f"/claims/{ID}/withdraw", claims.withdraw, True),
    ("POST", f"/claims/{ID}/resubmit", claims.resubmit, True),
    ("GET", "/settings", settings.get, True),
    ("PUT", "/settings", settings.put, True),
    ("GET", "/categories", categories, True),
    ("GET", r"/export/claims\.csv", export.claims_csv, True),
]]


class Request:
    """What a handler is given. Lives for one database transaction."""

    def __init__(self, conn, now, body, query, session, categories):
        self.conn, self.now, self.body, self.query = conn, now, body, query
        self.session, self.categories = session, categories
        self.user = None

    @property
    def reads_everything(self):
        return bool(self.user["treasurer"] or self.user["examiner"])

    def require_treasurer(self):
        if not self.user["treasurer"]:
            raise Refused(403, "Only a treasurer can do that")

    def require_reader_of_everything(self):
        if not self.reads_everything:
            raise Refused(403, "Only a treasurer or the examiner can see that")

    def require_not_examiner(self):
        if self.user["examiner"]:
            raise Refused(403, "The examiner can read but not change anything")


def _route(method, path):
    path_exists = False
    for route_method, pattern, handler, private in ROUTES:
        match = pattern.fullmatch(path)
        if match:
            path_exists = True
            if route_method == method:
                return handler, [int(group) for group in match.groups()], private
    if path_exists:
        raise Refused(405, "That method is not allowed here")
    raise Refused(404, "There is nothing at that address")


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # seconds; drops clients that stall

    def _handle(self):
        try:
            status, reply = self._dispatch()
        except Refused as refusal:
            status, reply = refusal.status, refusal.body
        except Exception:
            logging.exception("error handling %s %s", self.command, self.path)
            status, reply = 500, {"error": "Something went wrong on the server"}
        self._send(status, reply)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _handle

    def _dispatch(self):
        app = self.server.app
        url = urlsplit(self.path)
        raw = self._read_body()
        handler, args, private = _route(self.command, url.path)
        if handler is health:
            return health(None)
        # Anything already due happens before this call changes things.
        app.run_timed_work()
        scheme, _, session = self.headers.get("Authorization", "").partition(" ")
        session = session.strip() if scheme.lower() == "bearer" else ""
        with app.db.transaction() as conn:
            request = Request(conn, app.clock.now(), {}, dict(parse_qsl(url.query)),
                              session, app.categories)
            if private:
                request.user = session and members.session_member(conn, session, request.now)
                if not request.user:
                    raise Refused(401, "Please log in")
            if self.command in ("POST", "PUT", "PATCH"):
                request.body = _parse_body(raw)
            result = handler(request, *args)
        app.mailer.flush()
        return result

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise Refused(400, "Bad Content-Length")
        if not 0 <= length <= MAX_BODY:
            raise Refused(413, "The request is too large")
        return self.rfile.read(length)

    def _send(self, status, reply):
        if isinstance(reply, str):
            data, content_type = reply.encode("utf-8"), "text/csv; charset=utf-8"
        else:
            data, content_type = json.dumps(reply).encode("utf-8"), "application/json"
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)


def _parse_body(raw):
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        raise Refused(400, "The request body is not valid JSON")
    if not isinstance(body, dict):
        raise Refused(400, "The request body must be a JSON object")
    return body


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, address, app):
        self.app = app
        super().__init__(address, Handler)
