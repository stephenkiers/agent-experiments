"""HTTP: routing, authentication and JSON."""
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import members, trips
from .core import Refused, bad, iso

MAX_BODY = 64 * 1024
ROUTES = []


def route(method, pattern, who="member"):
    """who: 'anyone' (no login), 'member' (any login) or 'organiser'."""
    def register(handler):
        ROUTES.append((method, re.compile(pattern.replace("{id}", r"(\d{1,18})")), who, handler))
        return handler
    return register


class Request:
    def __init__(self, app, body, query, token, user):
        self.app, self.body, self.query, self.token, self.user = app, body, query, token, user

    def subject(self):
        """Whom a booking is for: the caller, or for organisers the given member_id."""
        member_id = self.body.get("member_id")
        if member_id is None:
            return self.user
        if type(member_id) is not int:
            raise bad("member_id must be a number.")
        if member_id != self.user["id"] and not self.user["organiser"]:
            raise Refused(403, "not_allowed", "Only organisers can act for someone else.")
        return members.require_member(self.app, member_id)


@route("GET", "/health", "anyone")
def health(r):
    return {}


@route("POST", "/login/request", "anyone")
def login_request(r):
    members.request_link(r.app, r.body.get("email"))
    return {}


@route("POST", "/login", "anyone")
def login(r):
    return members.log_in(r.app, r.body.get("token"))


@route("POST", "/logout")
def logout(r):
    members.log_out(r.app, r.token)
    return {}


@route("POST", "/logout/all")
def logout_all(r):
    members.log_out_everywhere(r.app, r.user["id"])
    return {}


@route("GET", "/me")
def me(r):
    full = members.public(r.user)
    return {"member_id": full["id"], **{k: full[k] for k in ("name", "email", "phone", "organiser")}}


@route("GET", "/me/trips")
def my_trips(r):
    return {"trips": trips.my_trips(r.app, r.user)}


@route("GET", "/members", "organiser")
def list_members(r):
    return {"members": members.list_members(r.app)}


@route("POST", "/members", "organiser")
def add_member(r):
    return 201, members.add(r.app, r.user, r.body)


@route("PATCH", "/members/{id}")
def change_member(r, member_id):
    members.change(r.app, r.user, member_id, r.body)
    return {}


@route("DELETE", "/members/{id}", "organiser")
def remove_member(r, member_id):
    members.remove(r.app, r.user, member_id)
    return {}


@route("POST", "/members/{id}/erase", "organiser")
def erase_member(r, member_id):
    members.erase(r.app, r.user, member_id)
    return {}


@route("GET", "/trips")
def list_trips(r):
    past = r.query.get("past", [""])[0].lower() == "true"
    return {"trips": trips.list_trips(r.app, r.user, past)}


@route("POST", "/trips", "organiser")
def create_trip(r):
    return 201, trips.create(r.app, r.user, r.body)


@route("GET", "/trips/{id}")
def get_trip(r, trip_id):
    return trips.view(r.app, trips.require_trip(r.app, trip_id), r.user, detail=True)


@route("PATCH", "/trips/{id}", "organiser")
def edit_trip(r, trip_id):
    trips.edit(r.app, r.user, trip_id, r.body)
    return {}


@route("POST", "/trips/{id}/copy", "organiser")
def copy_trip(r, trip_id):
    return 201, trips.copy(r.app, r.user, trip_id, r.body)


@route("POST", "/trips/{id}/cancel", "organiser")
def cancel_trip(r, trip_id):
    trips.cancel(r.app, r.user, trip_id, r.body.get("reason"))
    return {}


@route("POST", "/trips/{id}/reopen", "organiser")
def reopen_trip(r, trip_id):
    trips.reopen(r.app, r.user, trip_id)
    return {}


@route("POST", "/trips/{id}/signup")
def signup(r, trip_id):
    return trips.sign_up(r.app, trip_id, r.subject(), r.user, r.body.get("guest_name"))


@route("POST", "/trips/{id}/dropout")
def dropout(r, trip_id):
    guest_only = r.body.get("guest_only", False)
    if not isinstance(guest_only, bool):
        raise bad("guest_only must be true or false.")
    return trips.drop_out(r.app, trip_id, r.subject(), r.user, guest_only)


@route("POST", "/trips/{id}/accept")
def accept(r, trip_id):
    return trips.accept(r.app, trip_id, r.subject(), r.user)


@route("GET", "/stats", "organiser")
def stats(r):
    return trips.stats(r.app)


@route("GET", "/log", "organiser")
def read_log(r):
    rows = r.app.db.execute(
        "SELECT l.*, a.email AS by_email, a.erased AS by_erased, m.email AS member_email, "
        "m.erased AS member_erased FROM log l LEFT JOIN members a ON a.id=l.by_id "
        "LEFT JOIN members m ON m.id=l.member_id ORDER BY l.id")
    return {"log": [{
        "at": iso(row["at"]),
        "by": members.FORMER if row["by_erased"] else row["by_email"],
        "action": row["action"],
        "member": members.FORMER if row["member_erased"] else row["member_email"],
        "trip_id": row["trip_id"],
    } for row in rows.fetchall()]}


@route("GET", "/mail/failures", "organiser")
def mail_failures(r):
    return {"failures": r.app.mailer.failures()}


def handle(app, method, target, authorization, raw_body):
    """Carry out one request and return (status, reply)."""
    url = urlsplit(target)
    for wanted, pattern, who, handler in ROUTES:
        match = pattern.fullmatch(url.path)
        if wanted == method and match:
            break
    else:
        raise Refused(404, "not_found", "There is nothing at this address.")
    try:
        body = json.loads(raw_body) if raw_body.strip() else {}
        # Reject lone surrogates, which could not be saved.
        json.dumps(body, ensure_ascii=False).encode("utf-8")
    except (ValueError, RecursionError):
        raise bad("The request body is not valid JSON.")
    if not isinstance(body, dict):
        raise bad("The request body must be a JSON object.")
    scheme, _, token = (authorization or "").partition(" ")
    token = token.strip()
    with app.transaction():
        user = None
        if who != "anyone":
            if scheme.lower() == "bearer":
                user = members.token_owner(app, "session", token)
            if user is None:
                raise Refused(401, "not_logged_in", "Please log in.")
            if who == "organiser" and not user["organiser"]:
                raise Refused(403, "not_allowed", "Only organisers can do that.")
        request = Request(app, body, parse_qs(url.query), token, user)
        reply = handler(request, *map(int, match.groups()))
    return reply if isinstance(reply, tuple) else (200, reply)


def make_server(app, port):
    return ThreadingHTTPServer(("127.0.0.1", port), make_handler(app))


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def serve(self):
            try:
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    raise bad("Content-Length is not a number.")
                if not 0 <= length <= MAX_BODY:
                    raise bad("The request is too large.")
                status, reply = handle(app, self.command, self.path,
                                       self.headers.get("Authorization"), self.rfile.read(length))
                app.mailer.dispatch()
            except Refused as e:
                status, reply = e.status, {"error": e.code, "message": e.message}
            except Exception:
                app.log_error(f"error handling {self.command} {urlsplit(self.path).path}",
                              with_traceback=True)
                status, reply = 500, {"error": "server_error", "message": "Something went wrong."}
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = serve

        def log_message(self, *args):
            pass  # request lines are not kept; errors go to error.log

    return Handler
