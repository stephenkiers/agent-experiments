"""Every endpoint: who may call it and what it does."""
import re

from . import accounts, bookings, history, mail, members, trips
from .errors import Refused

ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"

ROUTES = []


def route(method, path, who):
    pattern = re.compile(path.replace("{id}", r"(\d{1,15})"))

    def register(handler):
        ROUTES.append((method, pattern, who, handler))
        return handler

    return register


class Request:
    def __init__(self, ctx, user, session, body, query, ids):
        self.ctx, self.user, self.session = ctx, user, session
        self.body, self.query, self.ids = body, query, ids

    def subject(self):
        """The member being acted for: yourself, or `member_id` if you're an organiser."""
        member_id = self.body.get("member_id")
        if member_id is None or (type(member_id) is int and member_id == self.user["id"]):
            return self.user
        if not self.user["organiser"]:
            raise Refused("Only an organiser can do this for someone else.", 403)
        if type(member_id) is not int or not 0 < member_id < 2 ** 62:
            raise Refused("member_id must be a member's number.", 400)
        member = members.get(self.ctx, member_id)
        if not member["active"]:
            raise Refused("That member has been removed from the club.")
        return member


@route("GET", "/health", ANYONE)
def health(request):
    return 200, {"ok": True}


@route("POST", "/login/request", ANYONE)
def login_request(request):
    accounts.request_link(request.ctx, request.body.get("email"))
    return 200, {"message": "If that address belongs to a member, a login link is on its way."}


@route("POST", "/login", ANYONE)
def login(request):
    return 200, accounts.log_in(request.ctx, request.body.get("token"))


@route("POST", "/logout", MEMBER)
def logout(request):
    accounts.log_out(request.ctx, request.session)
    return 200, {}


@route("POST", "/logout/all", MEMBER)
def logout_all(request):
    accounts.sign_out_everywhere(request.ctx, request.user["id"])
    return 200, {}


@route("GET", "/me", MEMBER)
def me(request):
    return 200, members.public(request.user)


@route("GET", "/members", ORGANISER)
def member_list(request):
    return 200, {"members": members.everyone(request.ctx)}


@route("POST", "/members", ORGANISER)
def member_add(request):
    return 201, {"id": members.add(request.ctx, request.user, request.body)}


@route("GET", "/members/{id}", ORGANISER)
def member_show(request):
    return 200, members.public(members.get(request.ctx, request.ids[0]))


@route("PATCH", "/members/{id}", ORGANISER)
def member_change(request):
    members.change(request.ctx, request.user, request.ids[0], request.body)
    return 200, {}


@route("DELETE", "/members/{id}", ORGANISER)
def member_remove(request):
    members.remove(request.ctx, request.user, request.ids[0])
    return 200, {}


@route("POST", "/members/{id}/erase", ORGANISER)
def member_erase(request):
    members.erase(request.ctx, request.user, request.ids[0])
    return 200, {}


@route("POST", "/members/{id}/signout", ORGANISER)
def member_sign_out(request):
    members.sign_out(request.ctx, request.user, request.ids[0])
    return 200, {}


@route("GET", "/trips", MEMBER)
def trip_list(request):
    include_past = request.query.get("past", "").lower() in ("1", "true", "yes")
    return 200, {"trips": trips.listing(request.ctx, request.user, include_past)}


@route("POST", "/trips", ORGANISER)
def trip_create(request):
    return 201, {"id": trips.create(request.ctx, request.user, request.body)}


@route("GET", "/trips/{id}", MEMBER)
def trip_show(request):
    return 200, trips.view(request.ctx, request.user, request.ids[0])


@route("PATCH", "/trips/{id}", ORGANISER)
def trip_change(request):
    trips.change(request.ctx, request.user, request.ids[0], request.body)
    return 200, {}


@route("POST", "/trips/{id}/cancel", ORGANISER)
def trip_cancel(request):
    trips.cancel(request.ctx, request.user, request.ids[0], request.body.get("reason"))
    return 200, {}


@route("POST", "/trips/{id}/signup", MEMBER)
def signup(request):
    return 200, bookings.sign_up(request.ctx, request.user, request.subject(), request.ids[0],
                                 request.body.get("guest_name"))


@route("POST", "/trips/{id}/dropout", MEMBER)
def dropout(request):
    return 200, bookings.drop_out(request.ctx, request.user, request.subject(), request.ids[0])


@route("POST", "/trips/{id}/remove-guest", MEMBER)
def remove_guest(request):
    return 200, bookings.remove_guest(request.ctx, request.user, request.subject(),
                                      request.ids[0])


@route("POST", "/trips/{id}/accept", MEMBER)
def accept(request):
    return 200, bookings.accept(request.ctx, request.user, request.subject(), request.ids[0])


@route("GET", "/log", ORGANISER)
def show_log(request):
    return 200, {"log": history.entries(request.ctx)}


@route("GET", "/mail/failures", ORGANISER)
def mail_failures(request):
    return 200, {"failures": mail.failures(request.ctx)}
