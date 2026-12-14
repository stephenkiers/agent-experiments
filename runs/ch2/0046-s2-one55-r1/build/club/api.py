"""The JSON-over-HTTP interface: routes, permissions and replies."""

import json
import logging
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import bookings, members, settings, trips
from .app import App
from .context import Refused

MAX_BODY = 64 * 1024
ROUTES = []


def route(method, pattern, who="member"):
    """Register a handler. `who` is 'anyone', 'member' or 'organiser'."""
    def register(handler):
        regex = re.compile(pattern.replace("{id}", r"(\d{1,15})"))
        ROUTES.append((method, regex, who, handler))
        return handler
    return register


# Each handler takes (ctx, user, body, query, *ids) and returns (status, reply).

@route("GET", "/health", "anyone")
def health(ctx, user, body, query):
    return 200, {"ok": True}


@route("POST", "/login/request", "anyone")
def login_request(ctx, user, body, query):
    members.request_login(ctx, body)
    return 200, {"ok": True}


@route("POST", "/login", "anyone")
def login(ctx, user, body, query):
    return 200, members.log_in(ctx, body)


@route("GET", "/members", "organiser")
def list_members(ctx, user, body, query):
    return 200, {"members": members.list_members(ctx)}


@route("POST", "/members", "organiser")
def add_member(ctx, user, body, query):
    return 201, {"id": members.add(ctx, body)}


@route("PATCH", "/members/{id}")
def update_member(ctx, user, body, query, member_id):
    members.update(ctx, user, member_id, body)
    return 200, {}


@route("DELETE", "/members/{id}", "organiser")
def remove_member(ctx, user, body, query, member_id):
    members.remove(ctx, member_id)
    return 200, {}


@route("GET", "/trips")
def list_trips(ctx, user, body, query):
    include_past = query.get("past") in (["true"], ["1"])
    return 200, {"trips": trips.list_all(ctx, user, include_past)}


@route("POST", "/trips", "organiser")
def create_trip(ctx, user, body, query):
    return 201, {"id": trips.create(ctx, user, body)}


@route("GET", "/trips/{id}")
def show_trip(ctx, user, body, query, trip_id):
    return 200, trips.show(ctx, user, trip_id)


@route("PATCH", "/trips/{id}", "organiser")
def update_trip(ctx, user, body, query, trip_id):
    trips.update(ctx, trip_id, body)
    return 200, {}


@route("POST", "/trips/{id}/cancel", "organiser")
def cancel_trip(ctx, user, body, query, trip_id):
    trips.cancel(ctx, trip_id)
    return 200, {}


def _subject(ctx, user, body):
    """Whom a booking call is about: the caller, or a member an organiser names."""
    member_id = body.get("member_id", user["id"])
    if type(member_id) is not int:
        raise Refused(400, "member_id must be a number.")
    if member_id == user["id"]:
        return user
    if not user["organiser"]:
        raise Refused(403, "Only an organiser can do that for someone else.")
    return members.get_active(ctx, member_id)


@route("POST", "/trips/{id}/signup")
def sign_up(ctx, user, body, query, trip_id):
    member = _subject(ctx, user, body)
    guest = body.get("guest_name")
    if guest is not None:
        guest = members.clean_line(guest, "guest_name", required=False) or None
    return 200, bookings.sign_up(ctx, trips.get(ctx, trip_id), member, guest)


@route("POST", "/trips/{id}/accept")
def accept(ctx, user, body, query, trip_id):
    member = _subject(ctx, user, body)
    return 200, bookings.accept(ctx, trips.get(ctx, trip_id), member)


@route("POST", "/trips/{id}/dropout")
def drop_out(ctx, user, body, query, trip_id):
    member = _subject(ctx, user, body)
    guest_only = members.clean_flag(body.get("guest_only", False), "guest_only")
    bookings.drop_out(ctx, trips.get(ctx, trip_id), member, guest_only)
    return 200, {}


class Handler(BaseHTTPRequestHandler):
    timeout = 30            # drop clients that stall

    def _handle(self):
        try:
            status, reply = self._dispatch()
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            logging.exception("Request failed")
            status, reply = 500, {"error": "Something went wrong."}
        payload = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _handle

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise Refused(400, "Bad Content-Length.")
        if not 0 <= length <= MAX_BODY:
            raise Refused(413, "The request is too large.")
        if not length:
            return {}
        try:
            body = json.loads(self.rfile.read(length))
        except (ValueError, RecursionError):
            raise Refused(400, "The body must be JSON.")
        if not isinstance(body, dict):
            raise Refused(400, "The body must be a JSON object.")
        return body

    def _dispatch(self):
        url = urlsplit(self.path)
        body = self._body()     # read before taking the database lock
        matches = [(method, who, handler, match)
                   for method, regex, who, handler in ROUTES
                   if (match := regex.fullmatch(url.path))]
        for method, who, handler, match in matches:
            if method == self.command:
                break
        else:
            raise Refused(405 if matches else 404,
                          "Method not allowed." if matches else "Not found.")

        def operation(ctx):
            user = None
            if who != "anyone":
                scheme, _, session = self.headers.get("Authorization", "").partition(" ")
                user = members.authenticate(ctx, scheme == "Bearer" and session.strip())
                if who == "organiser" and not user["organiser"]:
                    raise Refused(403, "Only an organiser can do that.")
            ids = [int(part) for part in match.groups()]
            return handler(ctx, user, body, parse_qs(url.query), *ids)

        return self.server.app.run(operation)

    def log_message(self, format, *args):
        # Paths only; bodies and headers, which hold tokens, are never logged.
        logging.info("%s %s", self.address_string(), format % args)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        port = int(os.environ["PORT"])
    except (KeyError, ValueError):
        raise SystemExit("Set PORT to the port number to listen on.")
    app = App(settings.load())
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.app = app
    app.start_ticker()
    logging.info("Listening on 127.0.0.1:%s", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
