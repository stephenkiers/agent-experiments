"""HTTP and JSON: routing, who may call what, and turning refusals into replies."""
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import booking, mail, members, transfer, trips
from .app import history
from .common import Refused, log

MAX_BODY = 64 * 1024
ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ROUTES = []


def route(method, pattern, who=MEMBER):
    def register(function):
        regex = re.compile("^" + pattern.replace("{id}", r"(\d{1,12})") + "$")
        ROUTES.append((method, regex, who, function))
        return function
    return register


class Request:
    def __init__(self, body, query, session):
        self.body = body
        self.query = query
        self.session = session


def subject_of(work, request):
    """Whose booking this is about: the caller's, or for organisers anyone's."""
    member_id = request.body.get("member_id")
    if member_id is None:
        return work.actor["id"]
    if type(member_id) is not int or not -2**62 < member_id < 2**62:
        raise Refused(400, "That member number isn't valid.")
    if member_id != work.actor["id"] and not work.actor["organiser"]:
        raise Refused(403, "Only an organiser can change someone else's booking.")
    return members.find_active(work, member_id)["id"]


@route("GET", "/health", ANYONE)
def health(work, request):
    return 200, {"ok": True}


@route("POST", "/login/request", ANYONE)
def login_request(work, request):
    members.request_link(work, request.body.get("email"))
    return 200, {}


@route("POST", "/login", ANYONE)
def login(work, request):
    return 200, members.log_in(work, request.body.get("token"))


@route("POST", "/logout")
def logout(work, request):
    members.log_out(work, request.session)
    return 200, {}


@route("POST", "/logout/all")
def logout_all(work, request):
    members.log_out_everywhere(work, work.actor["id"])
    return 200, {}


@route("GET", "/members", ORGANISER)
def list_members(work, request):
    return 200, {"members": members.everyone(work)}


@route("POST", "/members", ORGANISER)
def add_member(work, request):
    return 201, {"id": members.add(work, request.body)}


@route("PATCH", "/members/{id}", ORGANISER)
def update_member(work, request, member_id):
    return 200, members.update(work, member_id, request.body)


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(work, request, member_id):
    members.remove(work, member_id)
    return 200, {}


@route("POST", "/members/{id}/erase", ORGANISER)
def erase_member(work, request, member_id):
    members.erase(work, member_id)
    return 200, {}


@route("GET", "/me/trips")
def my_trips(work, request):
    return 200, {"trips": trips.mine(work)}


@route("GET", "/trips")
def list_trips(work, request):
    past = request.query.get("past", [""])[0].lower() == "true"
    return 200, {"trips": trips.listing(work, past)}


@route("POST", "/trips", ORGANISER)
def create_trip(work, request):
    return 201, {"id": trips.create(work, request.body)}


@route("GET", "/trips/{id}")
def show_trip(work, request, trip_id):
    return 200, trips.view(work, trip_id)


@route("POST", "/trips/{id}/copy", ORGANISER)
def copy_trip(work, request, trip_id):
    return 201, {"id": trips.copy(work, trip_id, request.body)}


@route("PATCH", "/trips/{id}", ORGANISER)
def update_trip(work, request, trip_id):
    trips.update(work, trip_id, request.body)
    return 200, trips.view(work, trip_id)


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(work, request, trip_id):
    trips.cancel(work, trip_id, request.body.get("reason") or "")
    return 200, trips.view(work, trip_id)


@route("POST", "/trips/{id}/reopen", ORGANISER)
def reopen_trip(work, request, trip_id):
    trips.reopen(work, trip_id)
    return 200, trips.view(work, trip_id)


@route("POST", "/trips/{id}/signup")
def signup(work, request, trip_id):
    guest = request.body.get("guest_name")
    if guest is not None:
        if not isinstance(guest, str) or not guest.strip() or len(guest) > 200:
            raise Refused(400, "Please give your guest's name.")
        guest = " ".join(guest.split())
    return 200, booking.sign_up(work, trip_id, subject_of(work, request), guest)


@route("POST", "/trips/{id}/dropout")
def dropout(work, request, trip_id):
    return 200, booking.drop_out(work, trip_id, subject_of(work, request))


@route("POST", "/trips/{id}/accept")
def accept(work, request, trip_id):
    return 200, booking.accept(work, trip_id, subject_of(work, request))


@route("DELETE", "/trips/{id}/guest")
def remove_guest(work, request, trip_id):
    return 200, booking.remove_guest(work, trip_id, subject_of(work, request))


@route("GET", "/stats", ORGANISER)
def read_stats(work, request):
    return 200, trips.stats(work)


@route("GET", "/log", ORGANISER)
def read_log(work, request):
    return 200, {"log": history(work)}


@route("GET", "/export", ORGANISER)
def export_club(work, request):
    return 200, transfer.export(work)


@route("GET", "/mail/failures", ORGANISER)
def mail_failures(work, request):
    return 200, {"failures": mail.failures(work)}


def dispatch(app, method, target, headers, raw_body):
    url = urlsplit(target)
    matches = [(m, r.match(url.path), who, f) for m, r, who, f in ROUTES]
    matches = [x for x in matches if x[1]]
    if not matches:
        raise Refused(404, "There is nothing at that address.")
    found = next((x for x in matches if x[0] == method), None)
    if found is None:
        raise Refused(405, "That can't be done at this address.")
    _, match, who, function = found

    try:
        body = json.loads(raw_body) if raw_body.strip() else {}
        # Refuses text that can't be stored or sent, such as lone surrogates.
        json.dumps(body, ensure_ascii=False).encode("utf-8")
    except (ValueError, RecursionError):
        raise Refused(400, "The request wasn't valid JSON.")
    if not isinstance(body, dict):
        raise Refused(400, "The request must be a JSON object.")
    scheme, _, session = headers.get("Authorization", "").partition(" ")
    session = session.strip() if scheme.lower() == "bearer" else ""
    request = Request(body, parse_qs(url.query), session)

    if function is health:
        return health(None, request)
    # Catch up with the clock first, so replies never lag behind it.
    app.tick()
    with app.work() as work:
        if who != ANYONE:
            work.actor = members.session_member(work, session)
            if who == ORGANISER and not work.actor["organiser"]:
                raise Refused(403, "Only organisers can do that.")
        reply = function(work, request, *(int(g) for g in match.groups()))
    app.mailer.kick()
    return reply


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def handle_request(self):
        try:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise Refused(400, "The request wasn't understood.")
            if not 0 <= length <= MAX_BODY:
                raise Refused(413, "That request is too large.")
            status, reply = dispatch(self.server.app, self.command, self.path, self.headers,
                                     self.rfile.read(length))
        except Refused as refusal:
            status, reply = refusal.status, {"message": refusal.message}
        except Exception:
            log.exception("error handling %s %s", self.command, urlsplit(self.path).path)
            status, reply = 500, {"message": "Something went wrong. Please try again."}
        self.reply(status, reply)

    do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = handle_request

    def reply(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        self.close_connection = True
        self.reply(code, {"message": "The request wasn't understood."})

    def log_message(self, format, *args):
        pass   # access logs would record who looked at what, for no benefit


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, app, port):
        super().__init__(("127.0.0.1", port), Handler)
        self.app = app
