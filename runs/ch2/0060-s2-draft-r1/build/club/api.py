"""Turns a request into a call on the club, and the result into a reply.

Nothing here touches sockets; see club/http.py for that.
"""

import json
import re
import traceback
from urllib.parse import parse_qs, urlsplit

from . import bookings, members, timed, trips
from .errors import Refused, bad_request, forbidden

MAIL_WAIT_SECONDS = 2.0

ROUTES = []  # (method, compiled path, access, function)


def route(method, path, access="member"):
    """access is "public", "member" (any logged-in member) or "organiser"."""
    def register(function):
        pattern = re.compile("^%s$" % path.replace("{id}", r"(\d{1,12})"))
        ROUTES.append((method, pattern, access, function))
        return function
    return register


class Request:
    def __init__(self, data, query, member):
        self.data = data
        self.query = query
        self.member = member


@route("GET", "/health", "public")
def health(tx, request):
    return 200, {"ok": True}


@route("POST", "/login/request", "public")
def login_request(tx, request):
    members.request_link(tx, request.data.get("email"))
    return 200, {"message": "If that address belongs to a member, a link is on its way."}


@route("POST", "/login", "public")
def login(tx, request):
    return 200, members.log_in(tx, request.data.get("token"))


@route("POST", "/members", "organiser")
def add_member(tx, request):
    return 201, {"id": members.add(tx, request.data)}


@route("DELETE", "/members/{id}", "organiser")
def remove_member(tx, request, member_id):
    members.remove(tx, member_id)
    return 200, {}


@route("POST", "/trips", "organiser")
def create_trip(tx, request):
    return 201, {"id": trips.create(tx, request.data, request.member)}


@route("PATCH", "/trips/{id}", "organiser")
def change_trip(tx, request, trip_id):
    trips.change(tx, trip_id, request.data)
    return 200, {}


@route("POST", "/trips/{id}/cancel", "organiser")
def cancel_trip(tx, request, trip_id):
    trips.cancel(tx, trip_id)
    return 200, {}


@route("GET", "/trips")
def list_trips(tx, request):
    past = request.query.get("past", [""])[0].lower() in ("1", "true", "yes")
    return 200, {"trips": trips.listing(tx, request.member, past)}


@route("GET", "/trips/{id}")
def show_trip(tx, request, trip_id):
    return 200, trips.detail(tx, trip_id, request.member)


@route("POST", "/trips/{id}/signup")
def sign_up(tx, request, trip_id):
    member, own = _subject(tx, request)
    return 200, bookings.sign_up(
        tx, trips.find(tx, trip_id), member, own, _guests(request.data))


@route("POST", "/trips/{id}/dropout")
def drop_out(tx, request, trip_id):
    member, own = _subject(tx, request)
    return 200, bookings.drop_out(tx, trips.find(tx, trip_id), member, own)


@route("POST", "/trips/{id}/accept")
def accept(tx, request, trip_id):
    member, own = _subject(tx, request)
    return 200, bookings.accept(tx, trips.find(tx, trip_id), member, own)


def _subject(tx, request):
    """Whose booking this is: the caller's, or `member_id` if an organiser says so."""
    member_id = request.data.get("member_id")
    if member_id is None or (type(member_id) is int and member_id == request.member["id"]):
        return request.member, True
    if not request.member["organiser"]:
        raise forbidden("Only an organiser can act for another member.")
    if type(member_id) is not int or not 0 < member_id < 10 ** 12:
        raise bad_request("member_id must be a member's id.")
    return members.find_active(tx, member_id), False


def _guests(data):
    """The guest names asked for: None if the request says nothing about guests."""
    if data.get("guest_names") is not None:
        names = data["guest_names"]
        if not isinstance(names, list):
            raise bad_request("guest_names must be a list of names.")
    elif data.get("guest_name") is not None:
        names = [data["guest_name"]]
    else:
        return None
    cleaned = [members.clean_text(n, "guest's name", required=False, limit=100) for n in names]
    return [name for name in cleaned if name]


def _find_route(method, path):
    path_exists = False
    for route_method, pattern, access, function in ROUTES:
        match = pattern.match(path)
        if match:
            path_exists = True
            if route_method == method:
                return access, function, [int(group) for group in match.groups()]
    if path_exists:
        raise Refused("That method is not allowed here.", 405)
    raise Refused("There is nothing at that address.", 404)


def _body(raw):
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw.decode("utf-8"))
        json.dumps(data, ensure_ascii=False).encode("utf-8")  # rejects lone surrogates
    except (ValueError, RecursionError):
        raise bad_request("The request body is not valid JSON.")
    if not isinstance(data, dict):
        raise bad_request("The request body must be a JSON object.")
    return data


def run_timed_work(app):
    with app.transaction() as tx:
        timed.run_due(tx)
    if tx.last_mail_id and app.mailer:
        app.mailer.wake()
    return tx.last_mail_id


def _send_now(app, last_mail_id):
    """Give queued mail its first try before carrying on, without waiting long."""
    if last_mail_id and app.mailer:
        app.mailer.wake()
        app.mailer.wait_for(last_mail_id, MAIL_WAIT_SECONDS)


def handle(app, method, target, authorization, raw_body):
    """Answer one request. Returns (status, reply object)."""
    try:
        url = urlsplit(target)
        access, function, ids = _find_route(method, url.path)
        data = _body(raw_body)
        if url.path == "/health":
            return 200, {"ok": True}
        # Bring things up to date with the clock before acting, and again after
        # so that, say, a late joiner's reminder goes at once. Mail already due
        # is sent first, so that this request cannot withdraw it.
        _send_now(app, run_timed_work(app))
        with app.transaction() as tx:
            member = None
            if access != "public":
                scheme, _, session = (authorization or "").partition(" ")
                member = members.from_session(
                    tx, session.strip() if scheme.lower() == "bearer" else "")
                if access == "organiser" and not member["organiser"]:
                    raise forbidden()
            reply = function(tx, Request(data, parse_qs(url.query), member), *ids)
        last_mail_id = max(tx.last_mail_id, run_timed_work(app))
        _send_now(app, last_mail_id)
        return reply
    except Refused as refusal:
        return refusal.status, {"error": refusal.message}
    except Exception:
        traceback.print_exc()
        return 500, {"error": "Something went wrong on our side."}
