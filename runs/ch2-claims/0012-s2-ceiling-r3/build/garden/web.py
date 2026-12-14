"""HTTP and JSON. Every call, and who may make it, is listed in ROUTES."""

import json
import logging
import re
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, unquote, urlsplit

from . import auth, categories, claims, members, reports, settings
from .errors import Refusal

log = logging.getLogger(__name__)

MAX_BODY = 64 * 1024
MAIL_WAIT_SECONDS = 2

# Who may call. None means no session is needed.
ANYONE = ("anyone logged in", lambda user: True)
CLAIMANT = ("members and treasurers", lambda user: not user["examiner"])
TREASURER = ("treasurers", lambda user: user["treasurer"])
AUDITOR = ("treasurers and the examiner", lambda user: user["treasurer"] or user["examiner"])

ID = r"(?P<id>[^/]+)"
ROUTES = [
    ("GET", r"/health", None, lambda app, request: (200, {"status": "ok"})),
    ("POST", r"/login/request", None, auth.request_link),
    ("POST", r"/login", None, auth.log_in),
    ("POST", r"/logout", ANYONE, auth.log_out),
    ("POST", r"/members", TREASURER, members.add),
    ("DELETE", rf"/members/{ID}", TREASURER, members.remove),
    ("GET", r"/claims", ANYONE, claims.listing),
    ("POST", r"/claims", CLAIMANT, claims.submit),
    ("GET", rf"/claims/{ID}", ANYONE, claims.show),
    ("POST", rf"/claims/{ID}/approve", TREASURER, claims.approve),
    ("POST", rf"/claims/{ID}/reject", TREASURER, claims.reject),
    ("POST", rf"/claims/{ID}/paid", TREASURER, claims.mark_paid),
    ("POST", rf"/claims/{ID}/withdraw", CLAIMANT, claims.withdraw),
    ("POST", rf"/claims/{ID}/resubmit", CLAIMANT, claims.resubmit),
    ("GET", r"/categories", ANYONE, categories.listing),
    ("GET", r"/settings", ANYONE, settings.read),
    ("PUT", r"/settings", TREASURER, settings.write),
    ("GET", r"/summary", AUDITOR, reports.summary),
    ("GET", r"/export/claims\.csv", AUDITOR, reports.export_csv),
]


@dataclass
class Request:
    params: dict
    query: dict
    data: dict
    session: str = ""
    user: object = field(default=None)


def find_route(method, path):
    path_known = False
    for route_method, pattern, access, handler in ROUTES:
        match = re.fullmatch(pattern, path)
        if match:
            path_known = True
            if route_method == method:
                return access, handler, match.groupdict()
    if path_known:
        raise Refusal("That cannot be done here.", status=405)
    raise Refusal("There is nothing at that address.", status=404)


def parse_body(raw):
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        data = None
    if not isinstance(data, dict):
        raise Refusal("The request body must be a JSON object.")
    return data


def handle(app, method, target, headers, raw_body):
    """Returns (status, body). A dict is sent as JSON, a string as CSV."""
    url = urlsplit(target)
    access, handler, params = find_route(method, unquote(url.path))
    app.run_due_jobs()  # so that nothing due is still pending when we answer
    mail_before = app.mailer.queued
    # One transaction per call: a refusal undoes everything, and two people
    # acting at once are dealt with one after the other.
    with app.db.transaction():
        request = Request(params=params, query=dict(parse_qsl(url.query)), data={})
        if access:
            scheme, _, session = headers.get("Authorization", "").partition(" ")
            request.session = session.strip() if scheme.lower() == "bearer" else ""
            request.user = auth.user_for(app, request.session)
            who, allowed = access
            if not allowed(request.user):
                raise Refusal(f"Only {who} can do that.", status=403)
        request.data = parse_body(raw_body)
        result = handler(app, request)
    if app.mailer.queued != mail_before:
        app.mailer.flush(MAIL_WAIT_SECONDS)  # best effort; it is retried anyway
    return result


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30  # seconds; a stalled client cannot hold a thread for ever

        def do_GET(self):
            self._serve()

        do_POST = do_PUT = do_DELETE = do_PATCH = do_GET

        def _serve(self):
            try:
                status, body = handle(app, self.command, self.path, self.headers, self._read_body())
            except Refusal as refusal:
                status, body = refusal.status, refusal.body
            except Exception:
                log.exception("Failed: %s %s", self.command, self.path)
                status, body = 500, {"reason": "Something went wrong. Please try again."}
            self._reply(status, body)

        def _read_body(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if not 0 <= length <= MAX_BODY:
                raise Refusal("That request is too large or badly formed.", status=413)
            return self.rfile.read(length)

        def _reply(self, status, body):
            if isinstance(body, str):
                content_type, payload = "text/csv; charset=utf-8", body.encode("utf-8")
            else:
                content_type, payload = "application/json", json.dumps(body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(payload)

        def send_error(self, code, message=None, explain=None):
            """Keep the standard library's own refusals in JSON too."""
            self._reply(code, {"reason": message or "That request could not be understood."})

    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64


def serve(app, port):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    server = Server(("127.0.0.1", port), make_handler(app))
    app.start_background_work()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
