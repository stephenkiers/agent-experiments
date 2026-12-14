"""HTTP: routing, who may call what, and turning results into replies."""

import json
import re
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import auth, claims, export, members, settings
from .errors import Refused, bad_request, forbidden, not_found

MAX_BODY = 64 * 1024

# Who may call a route.
ANYONE, LOGGED_IN, TREASURER, READS_ALL = "anyone", "logged in", "treasurer", "reads all"

ROUTES = []  # (method, path pattern, who, handler)


def route(method, path, who=LOGGED_IN):
    pattern = re.compile(path.replace("{id}", r"([0-9]{1,15})"))

    def register(handler):
        ROUTES.append((method, pattern, who, handler))
        return handler

    return register


class Call:
    def __init__(self, ctx, data, user=None, session=None):
        self.ctx, self.data, self.user, self.session = ctx, data, user, session


@route("GET", "/health", ANYONE)
def health(call):
    return 200, {"ok": True}


@route("POST", "/login/request", ANYONE)
def login_request(call):
    auth.request_link(call.ctx, call.data.get("email"))
    return 200, {"message": "Check your email for a login link."}


@route("POST", "/login", ANYONE)
def login(call):
    return 200, auth.log_in(call.ctx, call.data.get("token"))


@route("POST", "/logout")
def logout(call):
    auth.log_out(call.ctx, call.session)
    return 200, {}


@route("GET", "/members", TREASURER)
def list_members(call):
    return 200, {"members": members.listing(call.ctx)}


@route("POST", "/members", TREASURER)
def add_member(call):
    return 201, {"id": members.add(call.ctx, call.user, call.data)}


@route("PATCH", "/members/{id}", TREASURER)
def update_member(call, member_id):
    members.update(call.ctx, call.user, member_id, call.data)
    return 200, {}


@route("DELETE", "/members/{id}", TREASURER)
def remove_member(call, member_id):
    members.remove(call.ctx, call.user, member_id)
    return 200, {}


@route("POST", "/claims")
def submit_claim(call):
    return 201, {"id": claims.submit(call.ctx, call.user, call.data)}


@route("GET", "/claims")
def list_claims(call):
    return 200, {"claims": claims.listing(call.ctx, call.user)}


@route("GET", "/claims/{id}")
def show_claim(call, claim_id):
    return 200, claims.view(call.ctx, call.user, claim_id)


@route("POST", "/claims/{id}/approve", TREASURER)
def approve_claim(call, claim_id):
    claims.approve(call.ctx, call.user, claim_id)
    return show_claim(call, claim_id)


@route("POST", "/claims/{id}/reject", TREASURER)
def reject_claim(call, claim_id):
    claims.reject(call.ctx, call.user, claim_id, call.data)
    return show_claim(call, claim_id)


@route("POST", "/claims/{id}/paid", TREASURER)
def pay_claim(call, claim_id):
    claims.mark_paid(call.ctx, call.user, claim_id, call.data)
    return show_claim(call, claim_id)


@route("POST", "/claims/{id}/withdraw")
def withdraw_claim(call, claim_id):
    claims.withdraw(call.ctx, call.user, claim_id)
    return show_claim(call, claim_id)


@route("POST", "/claims/{id}/resubmit")
def resubmit_claim(call, claim_id):
    claims.resubmit(call.ctx, call.user, claim_id, call.data)
    return show_claim(call, claim_id)


@route("GET", "/settings")
def show_settings(call):
    return 200, settings.public(call.ctx)


@route("PUT", "/settings", TREASURER)
def change_settings(call):
    settings.change(call.ctx, call.user, call.data)
    return show_settings(call)


@route("GET", "/export/claims.csv", READS_ALL)
def export_claims(call):
    return 200, export.claims_csv(call.ctx)  # a str is sent as CSV


def _find_route(method, path):
    path_exists = False
    for route_method, pattern, who, handler in ROUTES:
        match = pattern.fullmatch(path)
        if match:
            path_exists = True
            if route_method == method:
                return who, handler, [int(group) for group in match.groups()]
    if path_exists:
        raise Refused(405, "That cannot be done at this address.")
    raise not_found("There is nothing at this address.")


def _check_allowed(who, user):
    if who == TREASURER and not user["treasurer"]:
        raise forbidden("Only a treasurer can do that.")
    if who == READS_ALL and not (user["treasurer"] or user["examiner"]):
        raise forbidden("Only a treasurer or the examiner can do that.")


class Handler(BaseHTTPRequestHandler):
    server_version = "GardenClaims"
    timeout = 30

    def do_GET(self):
        try:
            status, reply = self._handle()
        except Refused as refusal:
            status, reply = refusal.status, refusal.body
        except Exception:
            traceback.print_exc()
            status, reply = 500, {"error": "Something went wrong. Nothing was changed."}
        self._send(status, reply)

    do_POST = do_PUT = do_PATCH = do_DELETE = do_GET

    def _handle(self):
        raw = self._read_body()
        who, handler, ids = _find_route(self.command, self.path.split("?")[0])
        session = None
        scheme, _, value = self.headers.get("Authorization", "").partition(" ")
        if scheme.lower() == "bearer":
            session = value.strip()

        def work(ctx):
            user = None
            if who != ANYONE:
                user = auth.member_for_session(ctx, session)
                _check_allowed(who, user)
            return handler(Call(ctx, _parse_body(raw), user, session), *ids)

        return self.server.app.run(work)

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise bad_request("Bad Content-Length.") from None
        if not 0 <= length <= MAX_BODY:
            raise Refused(413, "That request is too big.")
        return self.rfile.read(length)

    def _send(self, status, reply):
        if isinstance(reply, str):
            content_type, payload = "text/csv; charset=utf-8", reply.encode("utf-8")
        else:
            content_type, payload = "application/json", json.dumps(reply).encode("ascii")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def send_error(self, code, message=None, explain=None):
        # The standard library's own refusals (bad request line, odd method) as JSON.
        self._send(405 if code == 501 else code, {"error": message or "Bad request."})


def _parse_body(raw):
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw)
        # Half a surrogate pair is valid JSON but cannot be saved.
        json.dumps(data, ensure_ascii=False).encode("utf-8")
    except (ValueError, RecursionError):
        data = None
    if not isinstance(data, dict):
        raise bad_request("The request body must be a JSON object.")
    return data


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64


def make_server(app, port):
    server = Server(("127.0.0.1", port), Handler)
    server.app = app
    return server
