"""The endpoints. Each handler gets a Call and returns (status, reply)."""
import re

from . import auth, bookings, fields, mail, members, trips
from .errors import Refused

ROUTES = []


def route(method, pattern, who="member"):
    """Register a handler. `who` is "anyone", "member" or "organiser"."""
    def register(handler):
        regex = re.compile(pattern.replace("{id}", r"(\d{1,18})"))
        ROUTES.append((method, regex, who, handler))
        return handler
    return register


class Call:
    def __init__(self, ctx, body, query, ids, user, session):
        self.ctx, self.body, self.query = ctx, body, query
        self.ids, self.user, self.session = ids, user, session

    @property
    def id(self):
        return self.ids[0]

    def target(self):
        """Whom a booking is for: the caller, or (organisers only) someone else."""
        if self.body.get("member_id") is None:
            return self.user["id"]
        member_id = fields.member_id(self.body["member_id"])
        if member_id != self.user["id"]:
            if not self.user["organiser"]:
                raise Refused(403, "Only an organiser can do that for someone else.")
            if not members.get(self.ctx, member_id)["active"]:
                raise Refused(409, "That person is no longer a member.")
        return member_id

    def trip(self, trip_id):
        return trips.view(self.ctx, bookings.get_trip(self.ctx, trip_id), self.user)


@route("GET", "/health", "anyone")
def health(call):
    return 200, {"ok": True}


@route("POST", "/login/request", "anyone")
def login_request(call):
    auth.request_link(call.ctx, fields.text(call.body, "email", "email address", limit=300))
    return 200, {}


@route("POST", "/login", "anyone")
def login(call):
    return 200, auth.log_in(call.ctx, fields.text(call.body, "token", "sign-in code", limit=500))


@route("POST", "/logout")
def logout(call):
    auth.log_out(call.ctx, call.session)
    return 200, {}


@route("POST", "/logout/all")
def logout_all(call):
    auth.log_out_everywhere(call.ctx, call.user["id"])
    return 200, {}


@route("GET", "/members", "organiser")
def list_members(call):
    return 200, {"members": members.everyone(call.ctx)}


@route("POST", "/members", "organiser")
def add_member(call):
    details = fields.member(call.body)
    return 201, {"id": members.add(call.ctx, call.user["id"], **details)}


@route("PATCH", "/members/{id}", "organiser")
def change_member(call):
    changes = fields.member(call.body, partial=True)
    return 200, members.update(call.ctx, call.user["id"], call.id, changes)


@route("DELETE", "/members/{id}", "organiser")
def remove_member(call):
    members.remove(call.ctx, call.user["id"], call.id)
    return 200, {}


@route("POST", "/members/{id}/erase", "organiser")
def erase_member(call):
    members.erase(call.ctx, call.user["id"], call.id)
    return 200, {}


@route("GET", "/me/trips")
def my_trips(call):
    return 200, {"trips": trips.mine(call.ctx, call.user)}


@route("GET", "/trips")
def list_trips(call):
    past = call.query.get("past", [""])[0].lower() == "true"
    return 200, {"trips": trips.listing(call.ctx, call.user, past)}


@route("POST", "/trips", "organiser")
def create_trip(call):
    return 201, {"id": trips.create(call.ctx, call.user["id"], fields.trip(call.body))}


@route("POST", "/trips/{id}/copy", "organiser")
def copy_trip(call):
    starts_at = fields.start_time(call.body)
    return 201, {"id": trips.copy(call.ctx, call.user["id"], call.id, starts_at)}


@route("GET", "/trips/{id}")
def show_trip(call):
    return 200, call.trip(call.id)


@route("PATCH", "/trips/{id}", "organiser")
def change_trip(call):
    trips.update(call.ctx, call.user["id"], call.id, fields.trip(call.body, partial=True))
    return 200, call.trip(call.id)


@route("POST", "/trips/{id}/cancel", "organiser")
def cancel_trip(call):
    reason = fields.text(call.body, "reason", "reason", limit=1000, required=False, lines=True)
    trips.cancel(call.ctx, call.user["id"], call.id, reason)
    return 200, call.trip(call.id)


@route("POST", "/trips/{id}/reopen", "organiser")
def reopen_trip(call):
    trips.reopen(call.ctx, call.user["id"], call.id)
    return 200, call.trip(call.id)


@route("POST", "/trips/{id}/signup")
def signup(call):
    return 200, bookings.sign_up(call.ctx, call.user["id"], call.target(), call.id,
                                 fields.guest_name(call.body))


@route("POST", "/trips/{id}/dropout")
def dropout(call):
    return 200, bookings.drop_out(call.ctx, call.user["id"], call.target(), call.id)


@route("POST", "/trips/{id}/accept")
def accept(call):
    return 200, bookings.accept(call.ctx, call.user["id"], call.target(), call.id)


@route("DELETE", "/trips/{id}/guest")
def remove_guest(call):
    return 200, bookings.remove_guest(call.ctx, call.user["id"], call.target(), call.id)


@route("GET", "/stats", "organiser")
def stats(call):
    return 200, trips.stats(call.ctx)


@route("GET", "/log", "organiser")
def history(call):
    rows = call.ctx.all(
        "SELECT l.*, a.email AS by_email, m.email AS member_email FROM log l"
        " JOIN members a ON a.id=l.actor_id LEFT JOIN members m ON m.id=l.member_id"
        " ORDER BY l.id")
    return 200, {"log": [{
        "at": row["at"],
        "by": row["by_email"] or members.FORMER,
        "action": row["action"],
        "member": None if row["member_id"] is None else row["member_email"] or members.FORMER,
        "trip_id": row["trip_id"],
    } for row in rows]}


@route("GET", "/mail/failures", "organiser")
def mail_failures(call):
    return 200, {"failures": mail.failures(call.ctx)}
