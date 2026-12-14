"""HTTP and JSON: reading requests, checking input and who may do what."""
import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import bookings, members, transfer, trips
from .clock import parse
from .errors import Refusal

MAX_BODY = 64 * 1024

ROUTES = []


def route(method, pattern, who="member"):
    """who: "anyone" (no login), "member" or "organiser"."""
    def add(handler):
        regex = re.compile(pattern.replace("{id}", r"(\d{1,18})") + "$")
        ROUTES.append((method, regex, who, handler))
        return handler
    return add


class Request:
    def __init__(self, club, conn, body, query, user):
        self.club, self.conn, self.body, self.query, self.user = club, conn, body, query, user

    def text(self, key, label, required=True, limit=200):
        value = self.body.get(key)
        if value is None and not required:
            return ""
        if not isinstance(value, str) or (required and not value.strip()):
            raise Refusal(f"Please fill in {label}.")
        value = value.strip()
        if len(value) > limit or any("\ud800" <= c <= "\udfff" for c in value):
            raise Refusal(f"Please use shorter, ordinary text for {label}.")
        return value

    def places(self):
        value = self.body.get("places")
        if type(value) is not int or not 0 <= value <= 10000:
            raise Refusal("Please give the number of places as a whole number.")
        return value

    def starts_at(self):
        try:
            return parse(self.body["starts_at"], self.club.config["zone"])
        except (KeyError, TypeError, AttributeError, ValueError, OverflowError):
            raise Refusal("Please give a proper date and time for the start.")

    def flag(self, key):
        value = self.body.get(key, False)
        if not isinstance(value, bool):
            raise Refusal("Please answer yes or no for the organiser choice.")
        return value

    def target(self):
        """The member an action is for: yourself, or (organisers only) another."""
        member_id = self.body.get("member_id")
        if member_id is None or (type(member_id) is int and member_id == self.user["id"]):
            return self.user
        if not self.user["organiser"]:
            raise Refusal("Only an organiser can do that for someone else.", 403)
        if type(member_id) is not int or not 0 < member_id < 2 ** 62:
            raise Refusal("We could not find that member in the club.", 404)
        return members.active(self.conn, member_id)


@route("GET", "/health", who="anyone")
def health(request):
    return 200, {"ok": True}


@route("POST", "/login/request", who="anyone")
def login_request(request):
    email = request.text("email", "your email address", limit=254)
    request.club.auth.request_link(request.conn, email)
    return 200, {"message": "If that address belongs to a member, "
                            "we have sent a login link to it."}


@route("POST", "/login", who="anyone")
def login(request):
    token = request.text("token", "the code from your login link")
    return 200, request.club.auth.log_in(request.conn, token)


@route("GET", "/members", who="organiser")
def list_members(request):
    rows = request.conn.execute("SELECT * FROM members WHERE active ORDER BY name, id")
    return 200, {"members": [
        {"id": r["id"], "email": r["email"], "name": r["name"], "phone": r["phone"],
         "organiser": bool(r["organiser"])} for r in rows]}


@route("POST", "/members", who="organiser")
def add_member(request):
    member_id = members.add(
        request.club, request.conn, request.user,
        email=request.text("email", "the email address", limit=254),
        name=request.text("name", "the name", limit=100),
        phone=request.text("phone", "the phone number", required=False, limit=50),
        organiser=request.flag("organiser"))
    return 201, {"id": member_id}


@route("DELETE", "/members/{id}", who="organiser")
def remove_member(request, member_id):
    members.remove(request.club, request.conn, request.user, member_id)
    return 200, {}


@route("POST", "/trips", who="organiser")
def create_trip(request):
    trip_id = trips.create(request.club, request.conn, request.user,
                           request.text("title", "the title"), request.starts_at(),
                           request.places())
    return 201, {"id": trip_id}


@route("PATCH", "/trips/{id}", who="organiser")
def change_trip(request, trip_id):
    if not request.body or set(request.body) - {"title", "starts_at", "places", "contacts"}:
        raise Refusal("Only the title, start, places and contacts of a trip can be changed.")
    changes = {}
    if "title" in request.body:
        changes["title"] = request.text("title", "the title")
    if "starts_at" in request.body:
        changes["starts_at"] = request.starts_at()
    if "places" in request.body:
        changes["places"] = request.places()
    if "contacts" in request.body:
        contacts = request.body["contacts"]
        if not isinstance(contacts, list) or not all(
                type(c) is int and 0 < c < 2 ** 62 for c in contacts):
            raise Refusal("Please choose the contacts from the list of organisers.")
        changes["contacts"] = contacts
    trips.change(request.club, request.conn, request.user, trip_id, changes)
    return 200, {}


@route("POST", "/trips/{id}/cancel", who="organiser")
def cancel_trip(request, trip_id):
    trips.cancel(request.club, request.conn, request.user, trip_id)
    return 200, {}


@route("GET", "/trips")
def list_trips(request):
    include_past = request.query.get("past", [""])[0].lower() in ("true", "1", "yes")
    return 200, {"trips": trips.list_all(request.club, request.conn, include_past)}


@route("GET", "/trips/{id}")
def show_trip(request, trip_id):
    return 200, trips.detail(request.club, request.conn, trip_id, request.user)


def _on_behalf(request, trip_id, member, action, mail_kind):
    """Record, and tell the member, when an organiser has acted for them."""
    if member["id"] == request.user["id"]:
        return
    members.record(request.club, request.conn, request.user, action, member, trip_id)
    trip = bookings.get_trip(request.conn, trip_id)
    state = bookings.state(request.club, request.conn, trip, member["id"])
    if mail_kind == "signed_up" and state["status"] == "waiting":
        mail_kind = "waiting_listed"
    booking = bookings.find(request.conn, trip_id, member["id"])
    bookings.notify(request.club, request.conn, trip, mail_kind, member["email"],
                    member["name"], position=state.get("position", ""),
                    guests=bookings.guest_words(booking) if booking else "")


@route("POST", "/trips/{id}/signup")
def signup(request, trip_id):
    member = request.target()
    guest = None
    if request.body.get("guest_name") not in (None, ""):
        guest = request.text("guest_name", "your guest's name", limit=100)
    changed = bookings.sign_up(request.club, request.conn, trip_id, member, guest)
    if changed:
        action = "signed up" if changed == "joined" else "added a guest"
        _on_behalf(request, trip_id, member, action, "signed_up")
    trip = bookings.get_trip(request.conn, trip_id)
    return 200, bookings.state(request.club, request.conn, trip, member["id"])


@route("POST", "/trips/{id}/dropout")
def dropout(request, trip_id):
    member = request.target()
    if bookings.drop_out(request.club, request.conn, trip_id, member):
        _on_behalf(request, trip_id, member, "dropped out", "dropped_out")
    return 200, {"status": "none"}


@route("POST", "/trips/{id}/accept")
def accept(request, trip_id):
    member = request.target()
    if bookings.accept(request.club, request.conn, trip_id, member):
        _on_behalf(request, trip_id, member, "accepted a place", "signed_up")
    return 200, {"status": "going"}


@route("GET", "/export", who="organiser")
def export(request):
    return 200, transfer.export(request.conn)


@route("GET", "/mail/failures", who="organiser")
def mail_failures(request):
    return 200, {"failures": request.club.mailer.failures(request.conn)}


@route("GET", "/log", who="organiser")
def show_log(request):
    rows = request.conn.execute("SELECT * FROM log ORDER BY id")
    return 200, {"log": [
        {"at": request.club.clock.local(r["at"]), "by": r["by"], "action": r["action"],
         "member": r["member"], "trip_id": r["trip_id"]} for r in rows]}


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # drop clients that stall

    def do_GET(self):
        self._serve()

    do_POST = do_PATCH = do_DELETE = do_PUT = do_GET

    def _serve(self):
        club = self.server.club
        try:
            status, reply = self._dispatch(club)
        except Refusal as e:
            status, reply = e.status, {"message": e.message}
        except Exception:
            logging.exception("Request failed")
            status, reply = 500, {"message": "Sorry, something went wrong on our side."}
        try:
            club.mailer.flush()  # before replying, so the mail is out when they hear back
        except Exception:
            logging.exception("Sending mail failed")  # the timer will try again
        self._reply(status, reply)

    def _dispatch(self, club):
        url = urlsplit(self.path)
        body = self._read_body()
        path_exists = False
        for method, regex, who, handler in ROUTES:
            match = regex.match(url.path)
            if not match:
                continue
            path_exists = True
            if method != self.command:
                continue
            # One transaction per request: a refusal part-way through changes nothing.
            with club.db.transaction() as conn:
                user = None
                if who != "anyone":
                    user = club.auth.identify(conn, self.headers)
                    if who == "organiser" and not user["organiser"]:
                        raise Refusal("Sorry, only an organiser can do that.", 403)
                request = Request(club, conn, body, parse_qs(url.query), user)
                return handler(request, *map(int, match.groups()))
        if path_exists:
            raise Refusal("That cannot be done at this address.", 405)
        raise Refusal("There is nothing at that address.", 404)

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= MAX_BODY:
                raise ValueError
            body = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(body, dict):
                raise ValueError
        except (ValueError, RecursionError):
            raise Refusal("Sorry, we could not understand what was sent.")
        return body

    def _reply(self, status, reply):
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """The library's own refusals (bad request line, odd method) as JSON too."""
        self.close_connection = True
        self._reply(405 if code == 501 else code,
                    {"message": "Sorry, we could not handle that request."})

    def log_message(self, format, *args):
        logging.debug(format, *args)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128  # many people pressing "sign up" at once

    def __init__(self, address, club):
        self.club = club
        super().__init__(address, Handler)


def make_server(club, port):
    return Server(("127.0.0.1", port), club)
