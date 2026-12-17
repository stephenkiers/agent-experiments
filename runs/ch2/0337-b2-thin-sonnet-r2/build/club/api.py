"""The endpoints: which call does what, and who may make it."""
import re
from dataclasses import dataclass

from . import accounts, bookings, fields, timed, trips
from .errors import Refused

ROUTES = []


def route(method, path, who="member"):
    """Register a handler. `who` is 'anyone', 'member' or 'organiser'."""
    pattern = re.compile(path.replace("{id}", r"(\d{1,12})"))

    def register(handler):
        ROUTES.append((method, pattern, who, handler))
        return handler
    return register


@dataclass
class Request:
    body: dict
    query: dict
    token: str
    user: object = None


def handle(ctx, method, path, request):
    for route_method, pattern, who, handler in ROUTES:
        match = pattern.fullmatch(path)
        if route_method != method or not match:
            continue
        if who != "anyone":
            request.user = accounts.member_for(ctx, "session", request.token)
            if request.user is None:
                raise Refused(401, "Please log in.")
            if who == "organiser" and not request.user["organiser"]:
                raise Refused(403, "Only organisers can do that.")
        reply = handler(ctx, request, *map(int, match.groups()))
        # So that anything now due (such as a late joiner's reminder) goes at once.
        timed.run_due(ctx)
        return reply
    raise Refused(404, "There is no such call.")


@route("GET", "/health", "anyone")
def health(ctx, request):
    return 200, {"ok": True}


@route("POST", "/login/request", "anyone")
def login_request(ctx, request):
    accounts.request_login(ctx, request.body)
    return 200, {"ok": True}


@route("POST", "/login", "anyone")
def login(ctx, request):
    return 200, accounts.log_in(ctx, request.body)


@route("GET", "/members", "organiser")
def list_members(ctx, request):
    rows = ctx.db.execute("SELECT * FROM members WHERE active = 1 ORDER BY name, id")
    return 200, {"members": [
        {"id": m["id"], "email": m["email"], "name": m["name"], "phone": m["phone"],
         "organiser": bool(m["organiser"])} for m in rows]}


@route("POST", "/members", "organiser")
def add_member(ctx, request):
    return 201, {"id": accounts.add(ctx, request.body)}


@route("PATCH", "/members/{id}", "organiser")
def update_member(ctx, request, member_id):
    accounts.update(ctx, member_id, request.body)
    return 200, {"ok": True}


@route("DELETE", "/members/{id}", "organiser")
def remove_member(ctx, request, member_id):
    accounts.remove(ctx, member_id)
    return 200, {"ok": True}


@route("GET", "/trips")
def list_trips(ctx, request):
    include_past = request.query.get("past") in ("1", "true")
    return 200, {"trips": trips.listing(ctx, include_past)}


@route("POST", "/trips", "organiser")
def create_trip(ctx, request):
    return 201, {"id": trips.create(ctx, request.user, request.body)}


@route("GET", "/trips/{id}")
def show_trip(ctx, request, trip_id):
    return 200, trips.detail(ctx, trip_id, request.user)


@route("PATCH", "/trips/{id}", "organiser")
def update_trip(ctx, request, trip_id):
    trips.update(ctx, trip_id, request.body)
    return 200, {"ok": True}


@route("POST", "/trips/{id}/cancel", "organiser")
def cancel_trip(ctx, request, trip_id):
    trips.cancel(ctx, trip_id)
    return 200, {"ok": True}


def _subject(ctx, request):
    """Who a booking call is about, and whether an organiser is acting for them."""
    if request.body.get("member_id") is None:
        return request.user, False
    member_id = fields.whole_number(request.body["member_id"], "member_id")
    if member_id == request.user["id"]:
        return request.user, False
    if not request.user["organiser"]:
        raise Refused(403, "Only organisers can act for another member.")
    return accounts.get_member(ctx, member_id), True


@route("POST", "/trips/{id}/signup")
def signup(ctx, request, trip_id):
    member, by_organiser = _subject(ctx, request)
    guest_name = fields.guest(request.body)
    if bookings.find(ctx, trip_id, member["id"]) is None:
        return 200, bookings.sign_up(ctx, trip_id, member, guest_name, by_organiser)
    # Signing up again changes the guest, but only if the body mentions one.
    if "guest_name" in request.body:
        return 200, bookings.change_guest(ctx, trip_id, member, guest_name, by_organiser)
    bookings.require_open(ctx, bookings.get_trip(ctx, trip_id))
    return 200, bookings.status_of(ctx, trip_id, member["id"])


@route("POST", "/trips/{id}/dropout")
def dropout(ctx, request, trip_id):
    member, by_organiser = _subject(ctx, request)
    bookings.drop_out(ctx, trip_id, member, by_organiser)
    return 200, {"ok": True}


@route("POST", "/trips/{id}/accept")
def accept(ctx, request, trip_id):
    member, _ = _subject(ctx, request)
    return 200, bookings.accept(ctx, trip_id, member)
