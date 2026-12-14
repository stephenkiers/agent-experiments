"""The HTTP side: which call does what, who may make it, and starting up."""
import json
import logging
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from . import auth, claims, export, members, settings, timed
from .app import App
from .errors import Refused, forbidden, invalid, not_found

log = logging.getLogger("garden")
MAX_BODY = 64 * 1024
TICK_SECONDS = 0.25
ROUTES = []

# Who may call
OPEN, MEMBER, TREASURER, OVERSIGHT = "anyone", "logged in", "treasurer", "treasurer or examiner"


def route(method, pattern, who=MEMBER):
    def register(handler):
        ROUTES.append((method, re.compile(pattern), who, handler))
        return handler
    return register


@route("GET", "/health", OPEN)
def health(request):
    return 200, {"status": "ok"}


@route("POST", "/login/request", OPEN)
def login_request(request):
    auth.request_link(request.work, request.data.get("email"))
    return 200, {}


@route("POST", "/login", OPEN)
def login(request):
    return 200, auth.log_in(request.work, request.data.get("token"))


@route("POST", "/logout")
def logout(request):
    auth.log_out(request.work, request.authorization)
    return 200, {}


@route("GET", "/members", OVERSIGHT)
def list_members(request):
    return 200, {"members": members.list_all(request.work)}


@route("POST", "/members", TREASURER)
def add_member(request):
    return 201, {"id": members.add(request.work, request.data)}


@route("PATCH", r"/members/([0-9]{1,12})", TREASURER)
def update_member(request, member_id):
    return 200, members.update(request.work, int(member_id), request.data)


@route("DELETE", r"/members/([0-9]{1,12})", TREASURER)
def remove_member(request, member_id):
    members.remove(request.work, int(member_id))
    return 200, {}


@route("POST", "/claims")
def submit_claim(request):
    return 201, {"id": claims.submit(request.work, request.member, request.data)}


@route("GET", "/claims")
def list_claims(request):
    return 200, {"claims": claims.list_for(request.work, request.member)}


@route("GET", "/claims/([^/]+)")
def show_claim(request, claim_id):
    claim = claims.visible(request.work, request.member, claim_id)
    return 200, claims.view(request.work, claim)


def claim_action(name, action, who):
    def handler(request, claim_id):
        action(request.work, request.member, claim_id, request.data)
        return 200, claims.view(request.work, claims.find(request.work, claim_id))
    route("POST", f"/claims/([^/]+)/{name}", who)(handler)


claim_action("withdraw", claims.withdraw, MEMBER)
claim_action("resubmit", claims.resubmit, MEMBER)
claim_action("approve", claims.approve, TREASURER)
claim_action("reject", claims.reject, TREASURER)
claim_action("paid", claims.mark_paid, TREASURER)
claim_action("correct-payment", claims.correct_payment, TREASURER)


@route("GET", "/categories")
def categories(request):
    return 200, {"categories": request.work.categories}


@route("GET", "/settings")
def show_settings(request):
    return 200, settings.view(request.work, claims.sees_all(request.member))


@route("PUT", "/settings", TREASURER)
def change_settings(request):
    settings.change(request.work, request.member, request.data)
    return 200, settings.view(request.work, True)


@route("GET", r"/export/claims\.csv", OVERSIGHT)
def export_claims(request):
    year = request.query.get("financial_year", [None])[0]
    return 200, export.claims_csv(request.work, year)


class Request:
    def __init__(self, work, authorization, query, raw_body):
        self.work = work
        self.authorization = authorization
        self.query = query
        self.raw_body = raw_body
        self.member = None

    @property
    def data(self):
        """The JSON body. Read only when wanted, so that 401 and 403 come first."""
        if not self.raw_body.strip():
            return {}
        try:
            data = json.loads(self.raw_body)
        except (ValueError, RecursionError):
            raise invalid("The request was not valid JSON.")
        if not isinstance(data, dict):
            raise invalid("The request must be a JSON object.")
        return data


def dispatch(app, method, target, authorization, raw_body):
    url = urlsplit(target)
    path = unquote(url.path)
    for route_method, pattern, who, handler in ROUTES:
        match = pattern.fullmatch(path)
        if route_method != method or not match:
            continue
        # Anything due by now happens first, so it sees things as they were.
        with app.work() as work:
            timed.run_due(work)
        with app.work() as work:
            request = Request(work, authorization, parse_qs(url.query), raw_body)
            if who != OPEN:
                request.member = auth.session_member(work, authorization)
                if who == TREASURER and not request.member["treasurer"]:
                    raise forbidden("Only a treasurer can do that.")
                if who == OVERSIGHT and not claims.sees_all(request.member):
                    raise forbidden("Only a treasurer or the examiner can see that.")
            return handler(request, *match.groups())
    raise not_found("There is nothing at that address.")


class Handler(BaseHTTPRequestHandler):
    timeout = 30
    app = None

    def _handle(self):
        try:
            length = self.headers.get("Content-Length", "0")
            if not re.fullmatch(r"[0-9]+", length):
                raise invalid("The request length was not understood.")
            if int(length) > MAX_BODY:
                raise Refused(413, "That request is too large.")
            status, body = dispatch(self.app, self.command, self.path,
                                    self.headers.get("Authorization"),
                                    self.rfile.read(int(length)))
        except Refused as refusal:
            status, body = refusal.status, refusal.body
        except Exception:
            log.exception("Failed to handle %s %s", self.command, urlsplit(self.path).path)
            status, body = 500, {"reason": "Something went wrong. Please try again."}
        self._reply(status, body)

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
        self.wfile.write(payload)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _handle

    def log_message(self, format, *args):
        pass    # Request lines are not logged.


def read_categories(path):
    """One per line. `other` is always available."""
    try:
        with open(path, encoding="utf-8-sig") as handle:
            lines = [line.strip() for line in handle]
    except FileNotFoundError:
        log.warning("%s is missing; the only category is 'other'", path)
        lines = []
    found = {}
    for name in [*lines, "other"]:
        if name:
            found.setdefault(name.casefold(), name)
    return list(found.values())


def _keep_time(app):
    while True:
        try:
            with app.work() as work:     # leaving this also retries unsent mail
                timed.run_due(work)
        except Exception:
            log.exception("Timed work failed")
        time.sleep(TICK_SECONDS)


def main():
    logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s")
    try:
        port, data_dir = int(os.environ["PORT"]), os.environ["DATA_DIR"]
    except (KeyError, ValueError):
        raise SystemExit("Set PORT to a port number and DATA_DIR to a folder.")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    Handler.app = App(data_dir, read_categories(os.path.join(root, "categories.txt")),
                      mail_command=os.environ.get("MAIL_COMMAND"),
                      treasurer_email=os.environ.get("TREASURER_EMAIL"))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=_keep_time, args=(Handler.app,), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
