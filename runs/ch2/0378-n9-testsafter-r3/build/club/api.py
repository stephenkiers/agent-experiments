"""The endpoints: who may call each one and what it returns."""
import re

from . import auth, bookings, members, timed, trips, validate
from .errors import Refused, bad_request, not_found

ROUTES = []


def route(method, path, who="member"):
    """who: "anyone" (no login), "member" (logged in) or "organiser"."""
    def register(function):
        pattern = re.compile("^" + path.replace("{id}", r"(\d{1,15})") + "$")
        ROUTES.append((method, pattern, who, function))
        return function
    return register


class Request:
    def __init__(self, data, query, session):
        self.data, self.query, self.session = data, query, session
        self.member = None


def handle(club, method, path, request):
    """Returns (status, body). Each call is one transaction; mail goes once it has committed."""
    matches = [(m, pattern.match(path), who, f) for m, pattern, who, f in ROUTES]
    matches = [entry for entry in matches if entry[1]]
    if not matches:
        raise not_found("address")
    for wanted, match, who, function in matches:
        if wanted == method:
            break
    else:
        raise Refused("method_not_allowed", "That cannot be done here.", 405)
    with club.db.transaction():
        if who != "anyone":
            request.member = auth.member_for(club, request.session)
            if who == "organiser" and not request.member["organiser"]:
                raise Refused("organisers_only", "Only organisers can do that.", 403)
        result = function(club, request, *map(int, match.groups()))
    if method != "GET":
        timed.run_due(club)  # e.g. a late sign-up gets its reminder straight away
        club.mail.kick()
    return result if isinstance(result, tuple) else (200, result or {})


@route("GET", "/health", "anyone")
def health(club, request):
    return {}


@route("POST", "/login/request", "anyone")
def login_request(club, request):
    auth.request_link(club, request.data)


@route("POST", "/login", "anyone")
def login(club, request):
    return auth.log_in(club, request.data)


@route("POST", "/logout")
def logout(club, request):
    auth.log_out(club, request.session)


@route("POST", "/logout/all")
def logout_all(club, request):
    auth.log_out_everywhere(club, request.member["id"])


@route("GET", "/members", "organiser")
def member_list(club, request):
    return {"members": members.listing(club)}


@route("POST", "/members", "organiser")
def member_add(club, request):
    return 201, {"id": members.add(club, request.member, request.data)}


@route("PATCH", "/members/{id}", "organiser")
def member_change(club, request, member_id):
    members.change(club, request.member, member_id, request.data)


@route("DELETE", "/members/{id}", "organiser")
def member_remove(club, request, member_id):
    members.switch_off(club, request.member, member_id)


@route("GET", "/me/trips")
def my_trips(club, request):
    return {"trips": trips.mine(club, request.member)}


@route("GET", "/trips")
def trip_list(club, request):
    include_past = request.query.get("past") == "true"
    return {"trips": trips.listing(club, request.member, include_past)}


@route("POST", "/trips", "organiser")
def trip_create(club, request):
    return 201, {"id": trips.create(club, request.member, request.data)}


@route("GET", "/trips/{id}")
def trip_show(club, request, trip_id):
    return trips.detail(club, trip_id, request.member)


@route("PATCH", "/trips/{id}", "organiser")
def trip_change(club, request, trip_id):
    trips.change(club, request.member, trip_id, request.data)


@route("POST", "/trips/{id}/copy", "organiser")
def trip_copy(club, request, trip_id):
    return 201, {"id": trips.copy(club, request.member, trip_id, request.data)}


@route("POST", "/trips/{id}/cancel", "organiser")
def trip_cancel(club, request, trip_id):
    trips.cancel(club, request.member, trip_id)


@route("POST", "/trips/{id}/reopen", "organiser")
def trip_reopen(club, request, trip_id):
    trips.reopen(club, request.member, trip_id)


def _subject(club, request):
    """Whose booking this is: the caller, or for organisers anyone named by member_id."""
    member_id = request.data.get("member_id")
    if member_id is None:
        return request.member
    if type(member_id) is not int or not 0 < member_id < 2**62:
        raise bad_request("member_id must be a member's number.")
    if member_id != request.member["id"] and not request.member["organiser"]:
        raise Refused("organisers_only", "Only organisers can do that for someone else.", 403)
    member = members.get(club, member_id)
    if not member["active"]:
        raise Refused("member_removed", "That person is no longer a member.")
    return member


@route("POST", "/trips/{id}/signup")
def signup(club, request, trip_id):
    guest_name = validate.text(request.data, "guest_name", required=False, limit=100)
    return bookings.sign_up(club, trips.get(club, trip_id), _subject(club, request),
                            request.member, guest_name or None)


@route("POST", "/trips/{id}/dropout")
def dropout(club, request, trip_id):
    return bookings.drop_out(club, trips.get(club, trip_id), _subject(club, request),
                             request.member)


@route("POST", "/trips/{id}/accept")
def accept(club, request, trip_id):
    return bookings.accept(club, trips.get(club, trip_id), _subject(club, request),
                           request.member)


@route("DELETE", "/trips/{id}/guest")
def guest_remove(club, request, trip_id):
    return bookings.remove_guest(club, trips.get(club, trip_id), _subject(club, request),
                                 request.member)


@route("GET", "/stats", "organiser")
def stats(club, request):
    return trips.stats(club)


@route("GET", "/export", "organiser")
def export(club, request):
    return {"trips": trips.export(club)}


@route("GET", "/log", "organiser")
def history(club, request):
    return {"log": club.history()}


@route("GET", "/mail/failures", "organiser")
def mail_failures(club, request):
    return {"failures": club.mail.failures()}
