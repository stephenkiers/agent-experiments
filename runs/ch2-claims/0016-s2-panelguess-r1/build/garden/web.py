"""HTTP: which calls exist, who may make them, and turning them into JSON."""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import accounts, claims, export, settings
from .errors import Refused

MAX_BODY = 64 * 1024

# Who may make a call
ANYONE = "anyone, without logging in"
LOGGED_IN = "anyone logged in"
CLAIMANT = "members and treasurers"  # not the examiner, who changes nothing
TREASURER = "treasurers"
READS_ALL = "treasurers and the examiner"

ROUTES = []


def route(method, pattern, who):
    def register(handler):
        ROUTES.append((method, re.compile(pattern), who, handler))
        return handler
    return register


class Request:
    def __init__(self, app, body, query, authorization):
        self.app = app
        self.db = app.db
        self.now = app.clock.now()
        self.body = body
        self.query = query
        self.authorization = authorization
        self.member = None


ID = r"([0-9]{1,15})"


@route("GET", "/health", ANYONE)
def health(request):
    return 200, {"ok": True}


@route("POST", "/login/request", ANYONE)
def login_request(request):
    accounts.request_link(request.db, request.now, request.app.login_url, request.body)
    return 200, {"ok": True}


@route("POST", "/login", ANYONE)
def login(request):
    return 200, accounts.log_in(request.db, request.now, request.body)


@route("POST", "/logout", LOGGED_IN)
def logout(request):
    accounts.log_out(request.db, request.authorization)
    return 200, {"ok": True}


@route("GET", "/members", TREASURER)
def get_members(request):
    return 200, accounts.list_members(request.db)


@route("POST", "/members", TREASURER)
def post_member(request):
    return 201, accounts.add_member(request.db, request.member, request.body)


@route("PATCH", f"/members/{ID}", TREASURER)
def patch_member(request, member_id):
    return 200, accounts.update_member(request.db, request.member, member_id, request.body)


@route("DELETE", f"/members/{ID}", TREASURER)
def delete_member(request, member_id):
    accounts.remove_member(request.db, request.member, member_id)
    return 200, {"ok": True}


@route("GET", "/categories", LOGGED_IN)
def get_categories(request):
    return 200, {"categories": request.app.categories}


@route("GET", "/claims", LOGGED_IN)
def get_claims(request):
    return 200, claims.list_claims(request.db, request.member)


@route("POST", "/claims", CLAIMANT)
def post_claim(request):
    return 201, claims.submit(request.db, request.now, request.member, request.body,
                              request.app.categories)


def _claim_reply(request, claim_id):
    return 200, claims.public(request.db, claims.find(request.db, request.member, claim_id))


@route("GET", f"/claims/{ID}", LOGGED_IN)
def get_claim(request, claim_id):
    return _claim_reply(request, claim_id)


@route("POST", f"/claims/{ID}/approve", TREASURER)
def approve_claim(request, claim_id):
    claims.approve(request.db, request.now, request.member, claim_id)
    return _claim_reply(request, claim_id)


@route("POST", f"/claims/{ID}/reject", TREASURER)
def reject_claim(request, claim_id):
    claims.reject(request.db, request.now, request.member, claim_id, request.body)
    return _claim_reply(request, claim_id)


@route("POST", f"/claims/{ID}/paid", TREASURER)
def pay_claim(request, claim_id):
    claims.mark_paid(request.db, request.now, request.member, claim_id, request.body)
    return _claim_reply(request, claim_id)


@route("POST", f"/claims/{ID}/withdraw", CLAIMANT)
def withdraw_claim(request, claim_id):
    claims.withdraw(request.db, request.now, request.member, claim_id)
    return _claim_reply(request, claim_id)


@route("POST", f"/claims/{ID}/resubmit", CLAIMANT)
def resubmit_claim(request, claim_id):
    claims.resubmit(request.db, request.now, request.member, claim_id, request.body,
                    request.app.categories)
    return _claim_reply(request, claim_id)


@route("GET", "/settings", READS_ALL)
def get_settings(request):
    return 200, settings.public(request.db)


@route("PUT", "/settings", TREASURER)
def put_settings(request):
    settings.change(request.db, request.member, request.body)
    return 200, settings.public(request.db)


@route("GET", r"/export/claims\.csv", READS_ALL)
def get_export(request):
    year = request.query.get("year", [None])[0]
    return 200, export.claims_csv(request.db, year)


def _authorise(request, who):
    if who == ANYONE:
        return
    member = accounts.signed_in_member(request.db, request.now, request.authorization)
    allowed = {
        LOGGED_IN: True,
        CLAIMANT: not member["examiner"],
        TREASURER: member["treasurer"],
        READS_ALL: claims.sees_all(member),
    }[who]
    if not allowed:
        raise Refused(403, f"Only {who} can do that.")
    request.member = member


def dispatch(app, method, target, authorization, body):
    """Returns (status, reply). A reply that is text is CSV; otherwise JSON."""
    url = urlsplit(target)
    path_exists = False
    for route_method, pattern, who, handler in ROUTES:
        match = pattern.fullmatch(url.path)
        if not match:
            continue
        path_exists = True
        if route_method != method:
            continue
        app.run_due_work()  # so that timed work and requests happen in order
        try:
            with app.lock, app.db:  # one transaction, undone if the call is refused
                request = Request(app, body, parse_qs(url.query), authorization)
                _authorise(request, who)
                if not isinstance(body, dict):
                    raise Refused(400, "The body must be a JSON object.")
                return handler(request, *map(int, match.groups()))
        finally:
            app.flush_outbox()
    if path_exists:
        raise Refused(405, "That method is not allowed here.")
    raise Refused(404, "There is nothing at that address.")


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # seconds a slow client may take

    def _handle(self):
        try:
            body = self._read_body()
            status, reply = dispatch(self.server.app, self.command, self.path,
                                     self.headers.get("Authorization"), body)
        except Refused as refusal:
            status, reply = refusal.status, refusal.body
        except Exception:
            logging.exception("Request failed")
            status, reply = 500, {"error": "Something went wrong."}
        self._send(status, reply)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _handle

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            raise Refused(413 if length > MAX_BODY else 400, "Bad or oversized request body.")
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, RecursionError):
            raise Refused(400, "The body is not valid JSON.")

    def _send(self, status, reply):
        if isinstance(reply, str):
            content_type, data = "text/csv; charset=utf-8", reply.encode("utf-8")
        else:
            content_type, data = "application/json", json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """Errors raised by the standard library are JSON too."""
        self._send(code, {"error": message or "Request refused."})


def make_server(app, port):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.app = app
    return server
