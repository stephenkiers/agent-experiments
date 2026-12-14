"""HTTP: the routes, who may call each, and turning results into replies."""
import json
import re
import sys
import traceback
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlsplit

from . import claims, members, settings, timed
from .common import Refused

MAX_BODY_BYTES = 64 * 1024
ID = r"([0-9]{1,15})"

# Who may call a route.
PUBLIC = "public"          # no session needed
ANYONE = "anyone"          # any logged-in person
CLAIMANT = "claimant"      # anyone but the examiner, who changes nothing
TREASURER = "treasurer"
AUDIT = "audit"            # treasurers and the examiner

ROUTES = []


def route(method, pattern, who, status=200):
    def register(handler):
        ROUTES.append((method, re.compile(pattern), who, status, handler))
        return handler
    return register


# Each handler gets (call, *ids from the path) and returns the reply body.

@route("GET", "/health", PUBLIC)
def health(call):
    return {"ok": True}


@route("POST", "/login/request", PUBLIC)
def login_request(call):
    members.request_link(call.db, call.now, call.data)
    return {}


@route("POST", "/login", PUBLIC)
def login(call):
    return members.log_in(call.db, call.now, call.data)


@route("POST", "/logout", ANYONE)
def logout(call):
    members.log_out(call.db, call.authorization)
    return {}


@route("GET", "/members", AUDIT)
def list_members(call):
    rows = call.db.execute("SELECT * FROM members ORDER BY id")
    return {"members": [members.public(m) for m in rows]}


@route("POST", "/members", TREASURER, status=201)
def add_member(call):
    return {"id": members.add(call.db, call.member, call.data)}


@route("PATCH", f"/members/{ID}", TREASURER)
def change_member(call, member_id):
    members.change(call.db, call.member, member_id, call.data)
    return {}


@route("DELETE", f"/members/{ID}", TREASURER)
def remove_member(call, member_id):
    members.remove(call.db, call.member, member_id)
    return {}


@route("GET", "/categories", ANYONE)
def list_categories(call):
    return {"categories": call.categories}


@route("GET", "/settings", ANYONE)
def get_settings(call):
    return settings.public(call.db)


@route("PUT", "/settings", TREASURER)
def put_settings(call):
    settings.change(call.db, call.member, call.data)
    return settings.public(call.db)


@route("POST", "/claims", CLAIMANT, status=201)
def submit_claim(call):
    return {"id": claims.submit(call.db, call.now, call.member, call.data, call.categories)}


@route("GET", "/claims", ANYONE)
def list_claims(call):
    return {"claims": claims.visible(call.db, call.member)}


@route("GET", f"/claims/{ID}", ANYONE)
def get_claim(call, claim_id):
    return claims.one(call.db, call.member, claim_id)


@route("POST", f"/claims/{ID}/approve", TREASURER)
def approve_claim(call, claim_id):
    claims.approve(call.db, call.now, call.member, claim_id)
    return {}


@route("POST", f"/claims/{ID}/reject", TREASURER)
def reject_claim(call, claim_id):
    claims.reject(call.db, call.now, call.member, claim_id, call.data)
    return {}


@route("POST", f"/claims/{ID}/paid", TREASURER)
def pay_claim(call, claim_id):
    claims.mark_paid(call.db, call.now, call.member, claim_id, call.data)
    return {}


@route("POST", f"/claims/{ID}/withdraw", CLAIMANT)
def withdraw_claim(call, claim_id):
    claims.withdraw(call.db, call.now, call.member, claim_id)
    return {}


@route("POST", f"/claims/{ID}/resubmit", CLAIMANT)
def resubmit_claim(call, claim_id):
    claims.resubmit(call.db, call.now, call.member, claim_id, call.data, call.categories)
    return {}


@route("GET", r"/export/claims\.csv", AUDIT)
def export(call):
    return claims.export_csv(call.db, call.query.get("year", [None])[0])


def _check_allowed(who, member):
    allowed = {
        ANYONE: True,
        CLAIMANT: not member["examiner"],
        TREASURER: member["treasurer"],
        AUDIT: claims.sees_everything(member),
    }[who]
    if not allowed:
        raise Refused(403, "You are not allowed to do that.")


class Call:
    """Everything a handler may need about one request."""


class Handler(BaseHTTPRequestHandler):
    timeout = 30
    app = None  # set by server.py

    def _handle(self):
        # Mail queued from here on is this request's, and is sent before we reply.
        queued_before = self.app.sender.newest()
        try:
            status, body = self._dispatch()
        except Refused as refusal:
            status, body = refusal.status, refusal.body
        except Exception:
            traceback.print_exc()
            status, body = 500, {"error": "Something went wrong."}
        self.app.sender.deliver(after=queued_before)
        self._reply(status, body)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _handle

    def _read_body(self):
        length = self.headers.get("Content-Length", "0")
        if not (length.isascii() and length.isdigit()):
            raise Refused(400, "Bad Content-Length.")
        if int(length) > MAX_BODY_BYTES:
            raise Refused(413, "That request is too big.")
        return self.rfile.read(int(length))

    def _dispatch(self):
        raw = self._read_body()
        url = urlsplit(self.path)
        for method, pattern, who, status, handler in ROUTES:
            match = pattern.fullmatch(url.path)
            if match and method == self.command:
                break
        else:
            raise Refused(404, "There is nothing here.")

        call = Call()
        call.query = parse_qs(url.query)
        call.categories = self.app.categories
        call.authorization = self.headers.get("Authorization")
        call.now = self.app.clock.now()
        # Catch up on timed mail before this request changes anything.
        with self.app.database.transaction() as db:
            timed.run_due(db, call.now)
        with self.app.database.transaction() as call.db:
            if who != PUBLIC:
                call.member = members.from_session(call.db, call.now, call.authorization)
                _check_allowed(who, call.member)
            call.data = self._parse(raw)
            return status, handler(call, *map(int, match.groups()))

    def _parse(self, raw):
        if not raw.strip():
            return {}
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError):
            raise Refused(400, "The body is not valid JSON.")
        if not isinstance(data, dict):
            raise Refused(400, "The body must be a JSON object.")
        return data

    def _reply(self, status, body):
        if isinstance(body, str):
            content_type, payload = "text/csv; charset=utf-8", body.encode("utf-8")
        else:
            content_type, payload = "application/json", json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def send_error(self, code, message=None, explain=None):
        """The standard library's own refusals, as JSON like ours."""
        self._reply(code, {"error": message or "Bad request."})
