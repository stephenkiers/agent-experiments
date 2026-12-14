"""JSON over HTTP: routing, who may call what, and replies."""
import json
import logging
import os
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import history, mail, members, trips
from .app import App
from .errors import Refused

log = logging.getLogger("club")
MAX_BODY = 64 * 1024
LOGIN_REQUEST_SECONDS = 0.25  # same reply time for members and strangers

ROUTES = []


def route(method, pattern, who="member"):
    """who: 'anyone' (no login), 'member' or 'organiser'."""
    def register(handler):
        ROUTES.append((method, re.compile(pattern.replace("{id}", r"(\d{1,12})")), who, handler))
        return handler
    return register


# Each handler gets (unit, request) and returns (status, reply).

@route("GET", "/health", "anyone")
def health(unit, request):
    return 200, {"ok": True}


@route("POST", "/login/request", "anyone")
def login_request(unit, request):
    members.request_login(unit, request.body)
    return 200, {"message": members.LOGIN_REPLY}


@route("POST", "/login", "anyone")
def login(unit, request):
    return 200, members.log_in(unit, request.body)


@route("POST", "/logout")
def logout(unit, request):
    members.log_out(unit, request.session, request.body.get("everywhere") is True)
    return 200, {}


@route("GET", "/me")
def me(unit, request):
    return 200, members.view(unit.actor)


@route("GET", "/members", "organiser")
def list_members(unit, request):
    return 200, {"members": members.everyone(unit)}


@route("POST", "/members", "organiser")
def add_member(unit, request):
    return 201, {"id": members.add(unit, request.body)}


@route("PATCH", "/members/{id}")
def edit_member(unit, request):
    return 200, members.edit(unit, request.id, request.body)


@route("DELETE", "/members/{id}", "organiser")
def remove_member(unit, request):
    members.remove(unit, request.id)
    return 200, {}


@route("GET", "/trips")
def list_trips(unit, request):
    past = request.query.get("past", "").lower() in ("1", "true", "yes")
    return 200, {"trips": trips.listing(unit, past)}


@route("POST", "/trips", "organiser")
def create_trip(unit, request):
    return 201, {"id": trips.create(unit, request.body)}


@route("GET", "/trips/{id}")
def show_trip(unit, request):
    return 200, trips.view(unit, trips.get(unit, request.id), detail=True)


@route("PATCH", "/trips/{id}", "organiser")
def edit_trip(unit, request):
    trips.edit(unit, request.id, request.body)
    return show_trip(unit, request)


@route("POST", "/trips/{id}/cancel", "organiser")
def cancel_trip(unit, request):
    trips.cancel(unit, request.id, request.body)
    return show_trip(unit, request)


@route("POST", "/trips/{id}/signup")
def sign_up(unit, request):
    return 200, trips.sign_up(unit, request.id, request.body)


@route("POST", "/trips/{id}/accept")
def accept(unit, request):
    return 200, trips.accept(unit, request.id, request.body)


@route("POST", "/trips/{id}/dropout")
def drop_out(unit, request):
    return 200, trips.drop_out(unit, request.id, request.body)


@route("GET", "/log", "organiser")
def read_log(unit, request):
    def number(key):
        value = request.query.get(key)
        return int(value) if value and value.isdigit() and len(value) <= 12 else None
    return 200, {"entries": history.entries(unit, number("trip_id"), number("member_id"))}


@route("GET", "/mail/failures", "organiser")
def mail_failures(unit, request):
    return 200, {"failures": mail.failures(unit)}


class Request:
    def __init__(self, body, query, session):
        self.body, self.query, self.session = body, query, session
        self.id = None


def dispatch(app, method, path, request):
    allowed_path = False
    for route_method, pattern, who, handler in ROUTES:
        match = pattern.fullmatch(path)
        if not match:
            continue
        allowed_path = True
        if route_method != method:
            continue
        request.id = int(match.group(1)) if match.groups() else None
        with app.unit() as unit:
            if who != "anyone":
                unit.actor = members.authenticate(unit, request.session)
                if who == "organiser" and not unit.actor["organiser"]:
                    raise Refused("only organisers can do that", 403)
            return handler(unit, request)
    if allowed_path:
        raise Refused("that method is not allowed here", 405)
    raise Refused("not found", 404)


class Handler(BaseHTTPRequestHandler):
    app = None
    timeout = 30  # don't let a stalled connection hold a thread for ever

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise Refused("bad Content-Length", 400)
        if not 0 <= length <= MAX_BODY:
            raise Refused("request too large", 413)
        raw = self.rfile.read(length)
        try:
            body = json.loads(raw) if raw.strip() else {}
        except (ValueError, RecursionError):
            raise Refused("the body is not valid JSON", 400)
        if not isinstance(body, dict):
            raise Refused("the body must be a JSON object", 400)
        return body

    def _handle(self):
        started = time.monotonic()
        url = urlsplit(self.path)
        try:
            query = {key: values[-1] for key, values in parse_qs(url.query).items()}
            scheme, _, session = self.headers.get("Authorization", "").partition(" ")
            request = Request(self._read_body(), query,
                              session.strip() if scheme.lower() == "bearer" else "")
            status, reply = dispatch(self.app, self.command, url.path, request)
        except Refused as refusal:
            status, reply = refusal.status, {"error": str(refusal)}
        except Exception:
            log.exception("error handling %s %s", self.command, url.path)
            status, reply = 500, {"error": "something went wrong on our side"}
        if self.command != "GET" and status < 300:
            if url.path == "/login/request":
                self.app.mail.wake(wait=LOGIN_REQUEST_SECONDS)
                time.sleep(max(0, started + LOGIN_REQUEST_SECONDS - time.monotonic()))
            else:
                self.app.mail.wake()
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = _handle

    def log_message(self, format, *args):
        log.info("%s %s", self.address_string(), format % args)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    missing = [key for key in ("PORT", "DATA_DIR", "ORGANISER_EMAIL") if not os.environ.get(key)]
    if missing:
        sys.exit("please set " + ", ".join(missing))
    Handler.app = App(os.environ["DATA_DIR"], os.environ.get("MAIL_SENDER") or "outbox")
    ThreadingHTTPServer.request_queue_size = 128  # everyone signs up at once
    server = ThreadingHTTPServer(("127.0.0.1", int(os.environ["PORT"])), Handler)
    Handler.app.start(os.environ["ORGANISER_EMAIL"])
    log.info("listening on 127.0.0.1:%s", server.server_port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
