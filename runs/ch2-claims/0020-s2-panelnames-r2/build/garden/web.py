"""HTTP: routing, reading requests and writing replies."""

import json
import re
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

from . import auth, claims, export, members, settings
from .errors import Refused, bad_input, not_found

LARGEST_BODY = 64 * 1024


class Request:
    """What a route handler is given."""

    def __init__(self, app, conn, raw_body, session, params):
        self.app = app
        self.conn = conn
        self.session = session
        self.params = params
        self.member = None  # set for routes that need a login
        self._raw_body = raw_body

    @property
    def body(self):
        if not self._raw_body.strip():
            return {}
        try:
            body = json.loads(self._raw_body)
        except (ValueError, RecursionError):
            body = None
        if not isinstance(body, dict):
            raise bad_input("The request could not be read; it must be a JSON object.")
        return body


# Each handler returns (status, reply). A str reply is sent as CSV.

def _anyone(handler):
    handler.public = True
    return handler


def _treasurer(handler):
    def checked(request):
        auth.require_treasurer(request.member)
        return handler(request)
    return checked


def _staff(handler):
    def checked(request):
        auth.require_treasurer_or_examiner(request.member)
        return handler(request)
    return checked


@_anyone
def health(r):
    return 200, {"status": "ok"}


@_anyone
def request_link(r):
    return auth.request_link(r.app, r.conn, r.body)


@_anyone
def log_in(r):
    return auth.log_in(r.app, r.conn, r.body)


def log_out(r):
    auth.log_out(r.conn, r.session)
    return 200, {}


@_treasurer
def add_member(r):
    return members.add(r.conn, r.member, r.body)


@_treasurer
def list_members(r):
    return members.list_all(r.conn)


@_treasurer
def update_member(r):
    return members.update(r.conn, r.member, int(r.params["id"]), r.body, r.session)


@_treasurer
def remove_member(r):
    return members.remove(r.conn, r.member, int(r.params["id"]))


def submit_claim(r):
    return claims.submit(r.app, r.conn, r.member, r.body)


def list_claims(r):
    return claims.list_for(r.conn, r.member)


def show_claim(r):
    return claims.show(r.conn, r.member, r.params["id"])


@_treasurer
def approve_claim(r):
    return claims.approve(r.app, r.conn, r.member, r.params["id"])


@_treasurer
def reject_claim(r):
    return claims.reject(r.app, r.conn, r.member, r.params["id"], r.body)


@_treasurer
def pay_claim(r):
    return claims.mark_paid(r.app, r.conn, r.member, r.params["id"], r.body)


def withdraw_claim(r):
    return claims.withdraw(r.app, r.conn, r.member, r.params["id"])


def resubmit_claim(r):
    return claims.resubmit(r.app, r.conn, r.member, r.params["id"], r.body)


@_staff
def get_settings(r):
    return 200, settings.as_json(r.conn, r.app.categories)


@_treasurer
def put_settings(r):
    return settings.update(r.conn, r.member, r.body, r.app.categories)


@_staff
def export_claims(r):
    return 200, export.claims_csv(r.conn)


MEMBER_ID = r"(?P<id>[0-9]{1,15})"
CLAIM_ID = r"(?P<id>[^/]+)"

ROUTES = [
    (re.compile(pattern), method, handler)
    for pattern, method, handler in [
        (r"/health", "GET", health),
        (r"/login/request", "POST", request_link),
        (r"/login", "POST", log_in),
        (r"/logout", "POST", log_out),
        (r"/members", "POST", add_member),
        (r"/members", "GET", list_members),
        (rf"/members/{MEMBER_ID}", "PATCH", update_member),
        (rf"/members/{MEMBER_ID}", "DELETE", remove_member),
        (r"/claims", "POST", submit_claim),
        (r"/claims", "GET", list_claims),
        (rf"/claims/{CLAIM_ID}", "GET", show_claim),
        (rf"/claims/{CLAIM_ID}/approve", "POST", approve_claim),
        (rf"/claims/{CLAIM_ID}/reject", "POST", reject_claim),
        (rf"/claims/{CLAIM_ID}/paid", "POST", pay_claim),
        (rf"/claims/{CLAIM_ID}/withdraw", "POST", withdraw_claim),
        (rf"/claims/{CLAIM_ID}/resubmit", "POST", resubmit_claim),
        (r"/settings", "GET", get_settings),
        (r"/settings", "PUT", put_settings),
        (r"/export/claims\.csv", "GET", export_claims),
    ]
]


def _route(method, path):
    path_exists = False
    for pattern, route_method, handler in ROUTES:
        match = pattern.fullmatch(path)
        if match:
            path_exists = True
            if route_method == method:
                return handler, {k: unquote(v) for k, v in match.groupdict().items()}
    if path_exists:
        raise Refused(405, "That is not something you can do here.")
    raise not_found("There is nothing at that address.")


def make_server(app, port):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30  # drop clients that stall

        def _handle(self):
            try:
                status, reply = self._respond()
            except Refused as refusal:
                status, reply = refusal.status, refusal.body
            except Exception:
                traceback.print_exc()
                status, reply = 500, {"reason": "Something went wrong on the server."}
            self._send(status, reply)

        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _handle

        def _read_body(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if length < 0:
                raise bad_input("The request could not be read.")
            if length > LARGEST_BODY:
                raise Refused(413, "The request is too big.")
            return self.rfile.read(length)

        def _respond(self):
            raw_body = self._read_body()
            handler, params = _route(self.command, urlsplit(self.path).path)
            scheme, _, session = self.headers.get("Authorization", "").partition(" ")
            session = session.strip() if scheme.lower() == "bearer" else ""

            # Timed work first, so it sees things as they were before this request.
            app.run_due()
            with app.db.transaction() as conn:
                request = Request(app, conn, raw_body, session, params)
                if not getattr(handler, "public", False):
                    request.member = auth.current_member(app, conn, session)
                result = handler(request)
            app.mailer.flush()
            return result

        def _send(self, status, reply):
            if isinstance(reply, str):
                content_type, data = "text/csv; charset=utf-8", reply.encode()
            else:
                content_type, data = "application/json", json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def send_error(self, code, message=None, explain=None):
            """Keep the standard library's own refusals in JSON too."""
            self._send(code, {"reason": "The request could not be understood."})

        def log_message(self, format, *args):
            # Paths only: bodies and headers hold tokens.
            print(format % args, file=sys.stderr)

    class Server(ThreadingHTTPServer):
        daemon_threads = True
        request_queue_size = 64

    return Server(("127.0.0.1", port), Handler)
