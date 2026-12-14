"""JSON over HTTP: the list of calls, who may make each, and error replies."""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import reports
from .errors import Refusal

LARGEST_BODY = 64 * 1024
log = logging.getLogger("garden.web")

# Who may make a call
PUBLIC = "public"        # no session needed
ANYONE = "anyone"        # any signed-in person
CLAIMANT = "claimant"    # members and treasurers; the examiner changes nothing
TREASURER = "treasurer"
READER = "reader"        # treasurers and the examiner

_MAY = {
    ANYONE: lambda member: True,
    CLAIMANT: lambda member: not member["examiner"],
    TREASURER: lambda member: member["treasurer"],
    READER: lambda member: member["treasurer"] or member["examiner"],
}

ROUTES = []


def route(method, pattern, who):
    def register(function):
        ROUTES.append((method, re.compile(pattern), who, function))
        return function
    return register


# Each handler returns (status, body). A str body is sent as CSV.

@route("GET", "/health", PUBLIC)
def health(app, request):
    return 200, {"ok": True}


@route("POST", "/login/request", PUBLIC)
def login_request(app, request):
    app.members.request_link(request.data)
    return 200, {}


@route("POST", "/login", PUBLIC)
def login(app, request):
    return 200, app.members.log_in(request.data)


@route("POST", "/logout", ANYONE)
def logout(app, request):
    app.members.log_out(request.session)
    return 200, {}


@route("POST", "/members", TREASURER)
def add_member(app, request):
    return 201, {"id": app.members.add(request.data)}


@route("DELETE", "/members/([0-9]{1,15})", TREASURER)
def remove_member(app, request, member_id):
    app.members.remove(int(member_id))
    return 200, {}


@route("POST", "/claims", CLAIMANT)
def submit_claim(app, request):
    return 201, {"id": app.claims.submit(request.member, request.data)}


@route("GET", "/claims", ANYONE)
def list_claims(app, request):
    status = request.query.get("status", [None])[0]
    return 200, {"claims": app.claims.listing(request.member, status)}


@route("GET", "/claims/([^/]+)", ANYONE)
def show_claim(app, request, claim_id):
    return 200, app.claims.show(request.member, claim_id)


@route("POST", "/claims/([^/]+)/approve", TREASURER)
def approve(app, request, claim_id):
    app.claims.approve(request.member, claim_id)
    return 200, app.claims.show(request.member, claim_id)


@route("POST", "/claims/([^/]+)/reject", TREASURER)
def reject(app, request, claim_id):
    app.claims.reject(request.member, claim_id, request.data)
    return 200, app.claims.show(request.member, claim_id)


@route("POST", "/claims/([^/]+)/paid", TREASURER)
def mark_paid(app, request, claim_id):
    app.claims.mark_paid(request.member, claim_id, request.data)
    return 200, app.claims.show(request.member, claim_id)


@route("POST", "/claims/([^/]+)/withdraw", CLAIMANT)
def withdraw(app, request, claim_id):
    app.claims.withdraw(request.member, claim_id)
    return 200, app.claims.show(request.member, claim_id)


@route("POST", "/claims/([^/]+)/resubmit", CLAIMANT)
def resubmit(app, request, claim_id):
    app.claims.resubmit(request.member, claim_id, request.data)
    return 200, app.claims.show(request.member, claim_id)


@route("GET", "/categories", ANYONE)
def list_categories(app, request):
    return 200, {"categories": app.claims.categories}


@route("GET", "/settings", ANYONE)
def show_settings(app, request):
    return 200, app.settings.shown()


@route("PUT", "/settings", TREASURER)
def change_settings(app, request):
    return 200, app.settings.change(request.data)


@route("GET", "/summary", READER)
def summary(app, request):
    with app.db.locked():
        return 200, reports.summary(app.claims, app.clock.today())


@route("GET", "/export/claims.csv", READER)
def export(app, request):
    with app.db.locked():
        return 200, reports.claims_csv(app.claims, app.members)


class Request:
    def __init__(self, data, query, session, member):
        self.data = data
        self.query = query
        self.session = session
        self.member = member


def _decode(raw):
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        raise Refusal("That request could not be read.")
    if not isinstance(data, dict):
        raise Refusal("That request could not be read.")
    return data


def handle(app, method, target, authorization, raw):
    url = urlsplit(target)
    for wanted, pattern, who, function in ROUTES:
        match = pattern.fullmatch(url.path)
        if wanted != method or not match:
            continue
        session, member = None, None
        if who != PUBLIC:
            scheme, _, session = (authorization or "").partition(" ")
            session = session.strip() if scheme.lower() == "bearer" else ""
            member = app.members.signed_in(session)
            if not _MAY[who](member):
                raise Refusal("You are not allowed to do that.", status=403)
        request = Request(_decode(raw), parse_qs(url.query), session, member)
        return function(app, request, *match.groups())
    raise Refusal("There is nothing at that address.", status=404)


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def _serve(self):
        try:
            status, body = handle(self.server.app, self.command, self.path,
                                  self.headers.get("Authorization"), self._read_body())
            if self.command != "GET":
                self.server.app.mailer.settle()
        except Refusal as refusal:
            status, body = refusal.status, refusal.body
        except Exception:
            log.exception("Failed on %s %s", self.command, urlsplit(self.path).path)
            status, body = 500, {"reason": "Something went wrong. Please try again."}
        self._reply(status, body)

    do_GET = do_POST = do_PUT = do_DELETE = _serve

    def _read_body(self):
        length = self.headers.get("Content-Length") or "0"
        if not length.isdigit() or int(length) > LARGEST_BODY:
            raise Refusal("That request is too big.", status=413)
        return self.rfile.read(int(length))

    def _reply(self, status, body):
        if isinstance(body, str):
            kind, payload = "text/csv; charset=utf-8", body.encode("utf-8")
        else:
            kind, payload = "application/json", json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def send_error(self, code, message=None, explain=None):
        """The library's own refusals (bad method and so on), as JSON."""
        self.close_connection = True
        self._reply(code, {"reason": "That request is not supported."})

    def log_message(self, *args):
        pass  # no access log; failures are logged above


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, port, app):
        super().__init__(("127.0.0.1", port), Handler)
        self.app = app
