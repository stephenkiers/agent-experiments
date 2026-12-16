"""The HTTP endpoints. Each handler runs inside one transaction and returns (status, reply)."""
import re

from . import auth, bookings, mail, members, transfer, trips, validate
from .errors import not_allowed, not_found

ROUTES = []
ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"


def route(method, pattern, who=MEMBER):
    def register(handler):
        regex = re.compile(pattern.replace("{id}", r"(\d{1,15})") + "$")
        ROUTES.append((method, regex, who, handler))
        return handler
    return register


class Request:
    def __init__(self, headers, body, query, login):
        self.headers, self.body, self.query, self.auth = headers, body, query, login
        self.member = None


def dispatch(ctx, request, method, path):
    for verb, regex, who, handler in ROUTES:
        match = regex.match(path)
        if verb == method and match:
            if who != ANYONE:
                request.member = request.auth.identify(ctx, request.headers)
                if who == ORGANISER and not request.member["organiser"]:
                    raise not_allowed()
            return handler(ctx, request, *map(int, match.groups()))
    raise not_found()


@route("GET", "/health", ANYONE)
def health(ctx, request):
    return 200, {"ok": True}


# Logging in and out

@route("POST", "/login/request", ANYONE)
def login_request(ctx, request):
    request.auth.request_link(ctx, validate.email(request.body.get("email")))
    return 200, {}


@route("POST", "/login", ANYONE)
def login(ctx, request):
    token = validate.text(request.body.get("token"), "token", limit=500)
    return 200, request.auth.log_in(ctx, token)


@route("POST", "/logout")
def logout(ctx, request):
    request.auth.log_out(ctx, request.headers, request.member, everywhere=False)
    return 200, {}


@route("POST", "/logout/all")
def logout_all(ctx, request):
    request.auth.log_out(ctx, request.headers, request.member, everywhere=True)
    return 200, {}


# Members

@route("GET", "/members", ORGANISER)
def list_members(ctx, request):
    return 200, {"members": members.everyone(ctx)}


@route("POST", "/members", ORGANISER)
def add_member(ctx, request):
    return 201, {"id": members.add(ctx, request.member, request.body)}


@route("GET", "/members/me")
def me(ctx, request):
    return 200, members.public(request.member)


@route("PATCH", "/members/me")
def change_me(ctx, request):
    if set(request.body) - {"name", "phone"}:
        raise not_allowed("You can change your name and phone number. Ask an organiser for anything else.")
    members.change(ctx, request.member, request.member["id"], request.body)
    return 200, {}


@route("PATCH", "/members/{id}", ORGANISER)
def change_member(ctx, request, member_id):
    members.change(ctx, request.member, member_id, request.body)
    return 200, {}


@route("DELETE", "/members/{id}", ORGANISER)
def switch_off_member(ctx, request, member_id):
    members.switch_off(ctx, request.member, member_id)
    return 200, {}


@route("POST", "/members/{id}/erase", ORGANISER)
def erase_member(ctx, request, member_id):
    members.erase(ctx, request.member, member_id)
    return 200, {}


# Trips

@route("GET", "/trips")
def list_trips(ctx, request):
    past = request.query.get("past", ["false"])[0].lower() == "true"
    return 200, {"trips": trips.listing(ctx, request.member, past)}


@route("POST", "/trips", ORGANISER)
def create_trip(ctx, request):
    return 201, {"id": trips.create(ctx, request.member, request.body)}


@route("GET", "/trips/{id}")
def show_trip(ctx, request, trip_id):
    return 200, trips.view(ctx, request.member, trips.get_trip(ctx, trip_id), detail=True)


@route("PATCH", "/trips/{id}", ORGANISER)
def change_trip(ctx, request, trip_id):
    trips.change(ctx, request.member, trip_id, request.body)
    return 200, {}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def cancel_trip(ctx, request, trip_id):
    trips.cancel(ctx, request.member, trip_id)
    return 200, {}


# Bookings

def _subject(ctx, request):
    """Who a booking call is about: the caller, or for organisers whoever member_id names."""
    member_id = request.body.get("member_id")
    if member_id is None or (type(member_id) is int and member_id == request.member["id"]):
        return request.member["id"]
    if not request.member["organiser"]:
        raise not_allowed("Only an organiser can do that for someone else.")
    if type(member_id) is not int or not 0 < member_id < 2 ** 62:
        raise validate.invalid("member_id must be a member's id.")
    if not members.get_member(ctx, member_id)["active"]:
        raise not_found("current member")
    return member_id


@route("POST", "/trips/{id}/signup")
def sign_up(ctx, request, trip_id):
    validate.only(request.body, "member_id", "guest_name")
    guest = validate.text(request.body.get("guest_name"), "guest_name", required=False, limit=100)
    return 200, bookings.sign_up(ctx, request.member, trips.get_trip(ctx, trip_id),
                                 _subject(ctx, request), guest)


@route("POST", "/trips/{id}/dropout")
def drop_out(ctx, request, trip_id):
    validate.only(request.body, "member_id")
    return 200, bookings.drop_out(ctx, request.member, trips.get_trip(ctx, trip_id), _subject(ctx, request))


@route("POST", "/trips/{id}/accept")
def accept(ctx, request, trip_id):
    validate.only(request.body, "member_id")
    return 200, bookings.accept(ctx, request.member, trips.get_trip(ctx, trip_id), _subject(ctx, request))


@route("DELETE", "/trips/{id}/guest")
def remove_guest(ctx, request, trip_id):
    validate.only(request.body, "member_id")
    return 200, bookings.remove_guest(ctx, request.member, trips.get_trip(ctx, trip_id),
                                      _subject(ctx, request))


# Records

@route("GET", "/log", ORGANISER)
def read_log(ctx, request):
    return 200, {"log": transfer.read_log(ctx)}


@route("GET", "/mail/failures", ORGANISER)
def mail_failures(ctx, request):
    return 200, {"failures": mail.failures(ctx)}


@route("GET", "/export", ORGANISER)
def export(ctx, request):
    return 200, transfer.export(ctx)
