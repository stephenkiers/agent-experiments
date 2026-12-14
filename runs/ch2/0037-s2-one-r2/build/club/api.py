"""The endpoints: which URL does what, and who may call it."""
import re

from . import bookings, fields, members, trips
from .errors import Refused

ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ROUTES = []


def route(method, path, who):
    def register(handler):
        pattern = re.compile(path.replace("{id}", r"(\d{1,15})") + r"\Z")
        ROUTES.append((method, pattern, who, handler))
        return handler
    return register


class Request:
    def __init__(self, tx, body, query, user, ids):
        self.tx, self.body, self.query, self.user, self.ids = tx, body, query, user, ids

    def subject(self):
        """The member a booking call is about: yourself, or for organisers `member_id`."""
        member_id = self.body.get("member_id")
        if member_id is None or member_id == self.user["id"]:
            return self.user
        if not self.user["organiser"]:
            raise Refused(403, "only an organiser can do this for someone else")
        return members.get(self.tx, fields.whole_number(member_id, "member_id"))

    def booking_args(self):
        member = self.subject()
        return member, member["id"] != self.user["id"]


def handle(tx, method, path, query, body, session):
    """Run one request and return (status, reply)."""
    path_known = False
    for route_method, pattern, who, handler in ROUTES:
        match = pattern.match(path)
        if not match:
            continue
        path_known = True
        if route_method != method:
            continue
        user = None
        if who != ANYONE:
            user = members.for_session(tx, session)
            if who == ORGANISER and not user["organiser"]:
                raise Refused(403, "only an organiser can do this")
        ids = [int(group) for group in match.groups()]
        return handler(Request(tx, body, query, user, ids))
    if path_known:
        raise Refused(405, "method not allowed")
    raise Refused(404, "not found")


@route("GET", "/health", ANYONE)
def health(request):
    return 200, {"ok": True}


@route("POST", "/login/request", ANYONE)
def request_login(request):
    members.request_login(request.tx, request.body)
    return 200, {"ok": True}


@route("POST", "/login", ANYONE)
def log_in(request):
    return 200, members.log_in(request.tx, request.body)


@route("GET", "/members", ORGANISER)
def list_members(request):
    return 200, {"members": members.listing(request.tx)}


@route("POST", "/members", ORGANISER)
def add_member(request):
    return 201, {"id": members.add(request.tx, request.body)}


@route("DELETE", "/members/{id}", ORGANISER)
def remove_member(request):
    members.remove(request.tx, request.ids[0])
    return 200, {"ok": True}


@route("POST", "/trips", ORGANISER)
def create_trip(request):
    return 201, {"id": trips.create(request.tx, request.body, request.user)}


@route("GET", "/trips", MEMBER)
def list_trips(request):
    include_past = request.query.get("past") == ["true"]
    return 200, {"trips": trips.listing(request.tx, request.user, include_past)}


@route("GET", "/trips/{id}", MEMBER)
def show_trip(request):
    return 200, trips.show(request.tx, request.ids[0], request.user)


@route("PATCH", "/trips/{id}", ORGANISER)
def change_trip(request):
    trips.change(request.tx, request.ids[0], request.body)
    return 200, {"ok": True}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(request):
    trips.cancel(request.tx, request.ids[0])
    return 200, {"ok": True}


@route("POST", "/trips/{id}/signup", MEMBER)
def sign_up(request):
    member, by_organiser = request.booking_args()
    return 200, bookings.sign_up(request.tx, request.ids[0], member, request.body, by_organiser)


@route("POST", "/trips/{id}/accept", MEMBER)
def accept(request):
    member, by_organiser = request.booking_args()
    return 200, bookings.accept(request.tx, request.ids[0], member, by_organiser)


@route("POST", "/trips/{id}/dropout", MEMBER)
def drop_out(request):
    member, by_organiser = request.booking_args()
    bookings.drop_out(request.tx, request.ids[0], member, by_organiser)
    return 200, {"ok": True}
