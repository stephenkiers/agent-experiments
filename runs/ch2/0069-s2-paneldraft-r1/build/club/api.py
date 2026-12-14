"""The routes: who may call what, and which function does it."""
import re

from . import auth, bookings, context, mail, members, trips

ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"
ROUTES = []


def route(method, pattern, who=MEMBER):
    def register(handler):
        regex = re.compile(pattern.replace("{id}", r"(\d{1,15})"))
        ROUTES.append((method, regex, who, handler))
        return handler
    return register


# Each handler gets (ctx, request) and returns (status, reply).
# request has: body, query, member, session, ids (numbers from the path).

@route("GET", "/health", ANYONE)
def health(ctx, request):
    return 200, {"ok": True}


@route("POST", "/login/request", ANYONE)
def login_request(ctx, request):
    auth.request_link(ctx, request.body)
    return 200, {"message": "If that address belongs to a member, a link is on its way."}


@route("POST", "/login", ANYONE)
def login(ctx, request):
    return 200, auth.log_in(ctx, request.body)


@route("POST", "/logout")
def logout(ctx, request):
    auth.log_out(ctx, request.session)
    return 200, {}


@route("POST", "/logout/all")
def logout_all(ctx, request):
    auth.revoke_all(ctx, request.member["id"])
    return 200, {}


@route("GET", "/members", ORGANISER)
def member_list(ctx, request):
    return 200, {"members": members.listing(ctx)}


@route("POST", "/members", ORGANISER)
def member_add(ctx, request):
    return 201, {"id": members.add(ctx, request.member, request.body)}


@route("PATCH", "/members/{id}", ORGANISER)
def member_update(ctx, request):
    members.update(ctx, request.member, request.ids[0], request.body)
    return 200, {}


@route("DELETE", "/members/{id}", ORGANISER)
def member_remove(ctx, request):
    members.remove(ctx, request.member, request.ids[0])
    return 200, {}


@route("POST", "/members/{id}/erase", ORGANISER)
def member_erase(ctx, request):
    members.erase(ctx, request.member, request.ids[0])
    return 200, {}


@route("POST", "/trips", ORGANISER)
def trip_create(ctx, request):
    return 201, {"id": trips.create(ctx, request.member, request.body)}


@route("GET", "/trips")
def trip_list(ctx, request):
    past = request.query.get("past", "").lower() in ("1", "true", "yes")
    return 200, {"trips": trips.listing(ctx, request.member, past)}


@route("GET", "/trips/{id}")
def trip_detail(ctx, request):
    return 200, trips.detail(ctx, request.member, request.ids[0])


@route("PATCH", "/trips/{id}", ORGANISER)
def trip_update(ctx, request):
    trips.update(ctx, request.member, request.ids[0], request.body)
    return 200, {}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def trip_cancel(ctx, request):
    trips.cancel(ctx, request.member, request.ids[0], request.body)
    return 200, {}


@route("POST", "/trips/{id}/signup")
def signup(ctx, request):
    trip = trips.get(ctx, request.ids[0])
    return 200, bookings.sign_up(ctx, request.member, trip, request.body)


@route("POST", "/trips/{id}/dropout")
def dropout(ctx, request):
    trip = trips.get(ctx, request.ids[0])
    bookings.drop_out(ctx, request.member, trip, request.body)
    return 200, {}


@route("POST", "/trips/{id}/accept")
def accept(ctx, request):
    trip = trips.get(ctx, request.ids[0])
    return 200, bookings.accept(ctx, request.member, trip, request.body)


@route("GET", "/log", ORGANISER)
def history(ctx, request):
    def number(key):
        value = request.query.get(key, "")
        return int(value) if re.fullmatch(r"\d{1,15}", value) else None
    return 200, {"log": context.history(ctx, number("trip_id"), number("member_id"))}


@route("GET", "/mail/failures", ORGANISER)
def mail_failures(ctx, request):
    return 200, {"failures": mail.failures(ctx)}
