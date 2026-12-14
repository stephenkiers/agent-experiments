"""The JSON-over-HTTP interface: routes, who may call them, and replies."""
import json
import re
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, mail, members, trips
from .clock import iso
from .errors import Refused

MAX_BODY = 64 * 1024
ANYONE, MEMBER, ORGANISER = range(3)
ROUTES = []


def route(method, path, who=MEMBER, status=200):
    def register(handler):
        pattern = re.compile(path.replace("{id}", r"(\d{1,15})"))
        ROUTES.append((method, pattern, who, status, handler))
        return handler
    return register


class Request:
    def __init__(self, ctx, mailer, body, query, session, member):
        self.ctx, self.mailer, self.body = ctx, mailer, body
        self.query, self.session, self.member = query, session, member

    def target_member(self):
        """The caller, or, for organisers, the member named in `member_id`."""
        member_id = self.body.get("member_id")
        if member_id is None or member_id == self.member["id"]:
            return self.member
        if not self.member["organiser"]:
            raise Refused("not_allowed", "Only organisers can do this for someone else.")
        if type(member_id) is not int or not 0 < member_id < 10 ** 15:
            raise Refused("bad_request", "member_id must be a member's id.")
        return members.get_current(self.ctx, member_id)


@route("GET", "/health", ANYONE)
def health(req):
    return {}


@route("POST", "/login/request", ANYONE)
def login_request(req):
    return auth.request_link(req.ctx, req.mailer, req.body)


@route("POST", "/login", ANYONE)
def login(req):
    return auth.log_in(req.ctx, req.body)


@route("POST", "/logout")
def logout(req):
    return auth.log_out(req.ctx, req.session)


@route("POST", "/logout/all")
def logout_all(req):
    return auth.log_out_everywhere(req.ctx, req.member)


@route("GET", "/me")
def who_am_i(req):
    return members.me(req.member)


@route("GET", "/members", ORGANISER)
def list_members(req):
    return members.listing(req.ctx)


@route("POST", "/members", ORGANISER, 201)
def add_member(req):
    return members.add(req.ctx, req.mailer, req.member, req.body)


@route("PATCH", "/members/{id}")
def change_member(req, member_id):
    return members.change(req.ctx, req.member, member_id, req.body)


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(req, member_id):
    return members.remove(req.ctx, req.mailer, req.member, member_id)


@route("POST", "/members/{id}/erase", ORGANISER)
def erase_member(req, member_id):
    return members.erase(req.ctx, req.mailer, req.member, member_id)


@route("POST", "/trips", ORGANISER, 201)
def create_trip(req):
    return trips.create(req.ctx, req.member, req.body)


@route("GET", "/trips")
def list_trips(req):
    past = req.query.get("past", [""])[0] == "true"
    return trips.listing(req.ctx, req.member, past)


@route("GET", "/trips/{id}")
def show_trip(req, trip_id):
    return trips.show(req.ctx, req.member, trip_id)


@route("PATCH", "/trips/{id}", ORGANISER)
def change_trip(req, trip_id):
    return trips.change(req.ctx, req.mailer, req.member, trip_id, req.body)


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(req, trip_id):
    return trips.cancel(req.ctx, req.mailer, req.member, trip_id, req.body)


@route("POST", "/trips/{id}/signup")
def sign_up(req, trip_id):
    return bookings.sign_up(req.ctx, req.mailer, req.member, req.target_member(), trip_id,
                            req.body.get("guest_name"))


@route("POST", "/trips/{id}/dropout")
def drop_out(req, trip_id):
    return bookings.drop_out(req.ctx, req.mailer, req.member, req.target_member(), trip_id,
                             req.body.get("guest_only") is True)


@route("POST", "/trips/{id}/accept")
def accept(req, trip_id):
    return bookings.accept(req.ctx, req.mailer, req.member, req.target_member(), trip_id)


@route("GET", "/log", ORGANISER)
def read_log(req):
    rows = req.ctx.all(
        "SELECT l.*, CASE WHEN a.erased THEN a.name ELSE a.email END AS by_email,"
        " CASE WHEN m.erased THEN m.name ELSE m.email END AS member_email FROM log l"
        " LEFT JOIN members a ON a.id = l.actor_id"
        " LEFT JOIN members m ON m.id = l.member_id ORDER BY l.id")
    return {"log": [{"at": iso(r["at"]), "by": r["by_email"], "action": r["action"],
                     "member": r["member_email"], "trip_id": r["trip_id"]} for r in rows]}


@route("GET", "/mail/failures", ORGANISER)
def mail_failures(req):
    return {"failures": [
        {"to": r["recipient"], "subject": r["subject"], "kind": r["kind"],
         "attempts": r["attempts"], "first_failed_at": iso(r["first_failed_at"]),
         "last_error": r["last_error"], "retrying": r["next_attempt_at"] is not None}
        for r in mail.failures(req.ctx)]}


def handle(app, method, target, authorization, raw_body):
    """Carry out one call and return (status, reply)."""
    url = urlsplit(target)
    path = url.path.rstrip("/") or "/"
    for route_method, pattern, who, status, handler in ROUTES:
        match = pattern.fullmatch(path)
        if match and route_method == method:
            break
    else:
        return 404, {"error": "not_found", "message": "There is nothing at that address."}

    try:
        body = json.loads(raw_body) if raw_body.strip() else {}
    except (ValueError, RecursionError):
        body = None
    scheme, _, session = (authorization or "").partition(" ")
    session = session.strip() if scheme.lower() == "bearer" else ""

    try:
        if not isinstance(body, dict):
            raise Refused("bad_request", "The request body must be a JSON object.")
        # Catch up with the clock first, so the call sees things as they now are.
        app.run_timed_work()
        with app.context() as ctx:
            member = None
            if who != ANYONE:
                member = auth.member_for(ctx, session)
                if who == ORGANISER and not member["organiser"]:
                    raise Refused("not_allowed", "Only organisers can do that.")
            request = Request(ctx, app.mailer, body, parse_qs(url.query), session, member)
            reply = handler(request, *map(int, match.groups()))
        if method != "GET":
            app.run_timed_work()  # e.g. a reminder that is already due
    except Refused as refusal:
        return refusal.status, {"error": refusal.code, "message": refusal.message}
    finally:
        app.deliver_soon()
    return status, reply


def make_server(app, port):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def _serve(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
                if not 0 <= length <= MAX_BODY:
                    self._reply(413, {"error": "bad_request", "message": "Request too large."})
                    return
                status, reply = handle(app, self.command, self.path,
                                       self.headers.get("Authorization"), self.rfile.read(length))
            except Exception:
                # The path only: query strings and bodies can hold private things.
                app.log_error(f"{self.command} {urlsplit(self.path).path} failed\n"
                              + traceback.format_exc())
                status, reply = 500, {"error": "server_error",
                                      "message": "Something went wrong on our side."}
            self._reply(status, reply)

        def _reply(self, status, reply):
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PATCH = do_DELETE = _serve

        def log_message(self, *args):
            pass

    class Server(ThreadingHTTPServer):
        daemon_threads = True
        request_queue_size = 64

    return Server(("127.0.0.1", port), Handler)
