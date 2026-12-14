"""HTTP: routing, who may call what, and JSON in and out."""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth, claims, members, reports
from .errors import Refusal

log = logging.getLogger(__name__)

MAX_BODY = 64 * 1024

# Who may call a route.
PUBLIC = "public"
ANYONE = "anyone logged in"
CLAIMANT = "member"        # anyone but the examiner, who changes nothing
TREASURER = "treasurer"
READER = "treasurer or examiner"

ROUTES = []


def route(method, pattern, access):
    def register(handler):
        ROUTES.append((method, re.compile(pattern), access, handler))
        return handler
    return register


class Request:
    def __init__(self, body, session, query):
        self.body = body
        self.session = session
        self.query = query
        self.actor = None


# Each handler returns (status, payload); a str payload is sent as CSV.

@route("GET", r"/health", PUBLIC)
def health(app, request):
    return 200, {}


@route("POST", r"/login/request", PUBLIC)
def login_request(app, request):
    auth.request_link(app, request.body)
    return 200, {}


@route("POST", r"/login", PUBLIC)
def login(app, request):
    return 200, auth.log_in(app, request.body)


@route("POST", r"/logout", ANYONE)
def logout(app, request):
    auth.log_out(app, request.session)
    return 200, {}


@route("GET", r"/members", TREASURER)
def list_members(app, request):
    rows = app.db.all("SELECT * FROM members ORDER BY id")
    return 200, {"members": [members.as_json(row) for row in rows]}


@route("POST", r"/members", TREASURER)
def add_member(app, request):
    return 201, {"id": members.add(app, request.actor, request.body)}


@route("PATCH", r"/members/([0-9]{1,15})", TREASURER)
def update_member(app, request, member_id):
    return 200, members.update(app, request.actor, int(member_id), request.body)


@route("DELETE", r"/members/([0-9]{1,15})", TREASURER)
def remove_member(app, request, member_id):
    members.remove(app, request.actor, int(member_id))
    return 200, {}


@route("POST", r"/claims", CLAIMANT)
def submit_claim(app, request):
    return 201, {"id": claims.submit(app, request.actor, request.body)}


@route("GET", r"/claims", ANYONE)
def list_claims(app, request):
    return 200, {"claims": claims.list_for(app.db, request.actor)}


@route("GET", r"/claims/([^/]+)", ANYONE)
def show_claim(app, request, claim_id):
    return 200, claims.as_json(app.db, claims.get_for(app.db, request.actor, claim_id))


def _claim_action(name, action, access):
    """POST /claims/{id}/<name>: do it, then return the whole updated claim."""
    def handler(app, request, claim_id):
        action(app, request.actor, claim_id, request.body)
        return 200, claims.as_json(app.db, claims.get_for(app.db, request.actor, claim_id))

    route("POST", rf"/claims/([^/]+)/{name}", access)(handler)


_claim_action("approve", claims.approve, TREASURER)
_claim_action("reject", claims.reject, TREASURER)
_claim_action("paid", claims.pay, TREASURER)
_claim_action("withdraw", claims.withdraw, CLAIMANT)
_claim_action("resubmit", claims.resubmit, CLAIMANT)


@route("GET", r"/settings", READER)
def show_settings(app, request):
    return 200, app.settings.read()


@route("PUT", r"/settings", TREASURER)
def change_settings(app, request):
    return 200, app.settings.change(app, request.actor, request.body)


@route("GET", r"/categories", ANYONE)
def show_categories(app, request):
    return 200, {"categories": app.categories}


@route("GET", r"/summary", READER)
def show_summary(app, request):
    return 200, reports.summary(app)


@route("GET", r"/export/claims\.csv", READER)
def export(app, request):
    return 200, reports.export_csv(app, request.query.get("year"))


def _check_access(access, actor):
    if access == TREASURER and not actor["treasurer"]:
        raise Refusal(403, "Only a treasurer can do that.")
    if access == READER and not claims.sees_everything(actor):
        raise Refusal(403, "Only a treasurer or the examiner can see that.")
    if access == CLAIMANT and actor["examiner"]:
        raise Refusal(403, "The examiner can read but not change anything.")


def dispatch(app, method, target, session, read_body):
    url = urlsplit(target)
    for wanted, pattern, access, handler in ROUTES:
        match = pattern.fullmatch(url.path)
        if wanted != method or not match:
            continue
        query = {k: v[0] for k, v in parse_qs(url.query, keep_blank_values=True).items()}
        request = Request(read_body(), session, query)
        if handler is health:
            return health(app, request)
        # Anything that fell due happens before this request changes things.
        app.run_due_work()
        with app.transaction():
            if access != PUBLIC:
                request.actor = auth.member_for_session(app, session)
                _check_access(access, request.actor)
            return handler(app, request, *match.groups())
    raise Refusal(404, "There is nothing at that address.")


class Handler(BaseHTTPRequestHandler):
    timeout = 30
    app = None  # set by make_server

    def _handle(self):
        try:
            raw = self._read_raw()
            scheme, _, session = self.headers.get("Authorization", "").partition(" ")
            session = session.strip() if scheme.lower() == "bearer" else ""
            status, payload = dispatch(
                self.app, self.command, self.path, session, lambda: _parse_body(raw))
        except Refusal as refusal:
            status, payload = refusal.status, refusal.body
        except Exception:
            log.exception("Request failed")
            status, payload = 500, {"reason": "Something went wrong. Please try again."}
        self._send(status, payload)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _handle

    def _read_raw(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0:
            raise Refusal(400, "The request is not properly formed.")
        if length > MAX_BODY:
            raise Refusal(413, "That request is too large.")
        return self.rfile.read(length)

    def _send(self, status, payload):
        if isinstance(payload, str):
            content, data = "text/csv; charset=utf-8", payload.encode("utf-8", "replace")
        else:
            content, data = "application/json", json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """Errors raised by the standard library are JSON too."""
        self._send(code, {"reason": message or "The request could not be handled."})


def _parse_body(raw):
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw)
        # Reject text that cannot be stored (lone surrogates).
        json.dumps(body, ensure_ascii=False).encode("utf-8")
    except (ValueError, RecursionError):
        raise Refusal(400, "The request body is not valid JSON.") from None
    if not isinstance(body, dict):
        raise Refusal(400, "The request body must be a JSON object.")
    return body


def make_server(app, port):
    handler = type("BoundHandler", (Handler,), {"app": app})
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    server.daemon_threads = True
    return server
