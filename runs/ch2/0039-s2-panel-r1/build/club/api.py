"""The HTTP interface: routes, JSON and permissions."""
import json
import re
import sys
import traceback
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, clock, mail, members, trips
from .errors import Refused

MAX_BODY = 64 * 1024
OPEN, MEMBER, ORGANISER = "open", "member", "organiser"
ROUTES = []


def route(method, pattern, who=MEMBER):
    def register(handler):
        ROUTES.append((method, re.compile(pattern + r"\Z"), who, handler))
        return handler
    return register


class Request:
    def __init__(self, ids, body, query, authorization):
        self.ids, self.body, self.query, self.authorization = ids, body, query, authorization
        self.member = None


@route("POST", r"/login/request", OPEN)
def login_request(ctx, request):
    auth.request_link(ctx, request.body)
    return 200, {"message": "If that address belongs to a member, a login link is on its way."}


@route("POST", r"/login", OPEN)
def login(ctx, request):
    return 200, auth.log_in(ctx, request.body)


@route("POST", r"/logout")
def logout(ctx, request):
    auth.log_out(ctx, request.authorization, request.member,
                 request.body.get("everywhere") is True)
    return 200, {}


@route("GET", r"/me")
def me(ctx, request):
    return 200, members.public(request.member)


@route("GET", r"/members", ORGANISER)
def list_members(ctx, request):
    rows = ctx.all("SELECT * FROM members ORDER BY active DESC, name COLLATE NOCASE, id")
    return 200, {"members": [members.public(row) for row in rows]}


@route("POST", r"/members", ORGANISER)
def add_member(ctx, request):
    return 201, {"id": members.add(ctx, request.member, request.body)}


@route("PATCH", r"/members/(\d{1,15})")
def change_member(ctx, request):
    members.change(ctx, request.member, request.ids[0], request.body)
    return 200, {}


@route("DELETE", r"/members/(\d{1,15})", ORGANISER)
def remove_member(ctx, request):
    members.remove(ctx, request.member, request.ids[0])
    return 200, {}


@route("GET", r"/trips")
def list_trips(ctx, request):
    past = request.query.get("past", [""])[0].lower() in ("1", "true", "yes")
    return 200, {"trips": trips.listing(ctx, request.member, past)}


@route("POST", r"/trips", ORGANISER)
def create_trip(ctx, request):
    return 201, {"id": trips.create(ctx, request.member, request.body)}


@route("GET", r"/trips/(\d{1,15})")
def show_trip(ctx, request):
    return 200, trips.show(ctx, request.member, request.ids[0])


@route("PATCH", r"/trips/(\d{1,15})", ORGANISER)
def change_trip(ctx, request):
    trips.change(ctx, request.member, request.ids[0], request.body)
    return 200, {}


@route("POST", r"/trips/(\d{1,15})/cancel", ORGANISER)
def cancel_trip(ctx, request):
    trips.cancel(ctx, request.member, request.ids[0], request.body)
    return 200, {}


@route("POST", r"/trips/(\d{1,15})/signup")
def sign_up(ctx, request):
    return 200, bookings.sign_up(ctx, request.member, request.ids[0], request.body)


@route("POST", r"/trips/(\d{1,15})/accept")
def accept(ctx, request):
    return 200, bookings.accept(ctx, request.member, request.ids[0], request.body)


@route("POST", r"/trips/(\d{1,15})/dropout")
def drop_out(ctx, request):
    bookings.drop_out(ctx, request.member, request.ids[0], request.body)
    return 200, {}


@route("GET", r"/log", ORGANISER)
def read_log(ctx, request):
    """Newest first. Narrow it with ?trip_id= or ?member_id=."""
    clauses, args = [], []
    for key in ("trip_id", "member_id"):
        value = request.query.get(key, [""])[0]
        if value:
            if not re.fullmatch(r"\d{1,15}", value):
                raise Refused(400, f"{key} must be a number")
            clauses.append(f"log.{key} = ?")
            args.append(int(value))
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = ctx.all(
        "SELECT log.*, a.name AS actor_name, m.name AS member_name, t.title AS trip_title"
        " FROM log LEFT JOIN members a ON a.id = actor_id"
        " LEFT JOIN members m ON m.id = log.member_id"
        f" LEFT JOIN trips t ON t.id = trip_id {where} ORDER BY log.id DESC", *args)
    entries = []
    for row in rows:
        entry = {key: row[key] for key in row.keys() if key != "id"}
        entry["at_local"] = ctx.settings.short(clock.parse(row["at"]))
        entries.append(entry)
    return 200, {"log": entries}


@route("GET", r"/mail/failures", ORGANISER)
def mail_failures(ctx, request):
    return 200, {"failures": mail.failures(ctx)}


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30
        server_version = "WalkingClub"
        sys_version = ""

        def do_GET(self):
            self._handle()

        do_POST = do_PATCH = do_PUT = do_DELETE = do_GET

        def log_message(self, format, *args):
            pass  # errors are printed where they happen; login tokens are never logged

        def _handle(self):
            try:
                status, reply = self._answer()
            except Refused as refusal:
                status, reply = refusal.status, {"error": refusal.message}
            except Exception:
                traceback.print_exc(file=sys.stderr)
                status, reply = 500, {"error": "something went wrong; please try again"}
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _body(self):
            length = self.headers.get("Content-Length", "0").strip()
            if not re.fullmatch(r"\d{1,9}", length):
                raise Refused(400, "bad Content-Length")
            if int(length) > MAX_BODY:
                raise Refused(413, "request is too large")
            raw = self.rfile.read(int(length))
            if not raw.strip():
                return {}
            try:
                body = json.loads(raw.decode("utf-8"))
            except (ValueError, RecursionError):
                raise Refused(400, "the request body is not valid JSON")
            if not isinstance(body, dict):
                raise Refused(400, "the request body must be a JSON object")
            return body

        def _answer(self):
            url = urlsplit(self.path)
            body = self._body()
            if url.path == "/health" and self.command == "GET":
                return 200, {"ok": True}
            known_path = False
            for method, pattern, who, handler in ROUTES:
                match = pattern.match(url.path)
                if not match:
                    continue
                known_path = True
                if method != self.command:
                    continue
                request = Request([int(i) for i in match.groups()], body, parse_qs(url.query),
                                  self.headers.get("Authorization"))

                def operation(ctx):
                    if who != OPEN:
                        request.member = auth.who(ctx, request.authorization)
                        if who == ORGANISER and not request.member["organiser"]:
                            raise Refused(403, "only an organiser can do this")
                    return handler(ctx, request)

                return app.perform(operation, writes=self.command != "GET",
                                   private=handler is login_request)
            if known_path:
                raise Refused(405, "that method is not allowed here")
            raise Refused(404, "not found")

    return Handler
