"""Booking endpoints: members sign up, drop out, accept offered places and remove guests.

    POST   /trips/{id}/signup  member  {"guest_name"?, "member_id"?}
    POST   /trips/{id}/dropout member  {"member_id"?}
    POST   /trips/{id}/accept  member  {"member_id"?}
    DELETE /trips/{id}/guest   member  {"member_id"?}

Each replies 200 with ``{"status": "going"}``, ``{"status": "waiting",
"position": n}`` or ``{"status": "none"}``.  Repeating a call is harmless: it
just shows where the member stands.  An organiser acts for someone else by
passing their ``member_id``; the member is emailed about it and the log
shows who did it.  The rules are in bookings.py.
"""

from . import bookings, members, trips, validate
from .auth import MEMBER
from .errors import INVALID_INPUT, NOT_ALLOWED, NOT_FOUND, ApiError

GUEST_NAME_LENGTH = 100


def setup(app):
    app.member_hooks.switched_off.append(
        lambda state, member, now: bookings.free_switched_off(app, state, member, now))
    for kind in ("places_changed", "time_changed"):
        getattr(app.trip_hooks, kind).append(
            lambda state, trip, now: bookings.settle(app, state, trip, now))


def _target(state, req, body, must_be_active):
    """The member the call is about: the caller, or ``member_id`` if an organiser sent one."""
    member_id = validate.whole_number(body, "member_id", required=False)
    if member_id is None or member_id == req.member["id"]:
        member_id = req.member["id"]
    elif not req.member["organiser"]:
        raise ApiError(NOT_ALLOWED, "Only organisers can change someone else's booking.")
    member = members.get(state, member_id)
    if member is None:
        raise ApiError(NOT_FOUND, "There is no such member.")
    if must_be_active and not member["active"]:
        raise ApiError(INVALID_INPUT, "That member has been switched off, so cannot be booked.")
    return member


def _begin(app, state, req, body, must_be_active=False):
    """(now, trip, member) for a booking call, inside its transaction."""
    now = app.clock.now()
    trip = trips.find(state, req.params["id"])
    return now, trip, _target(state, req, body, must_be_active)


def register(router):
    @router.route("POST", "/trips/{id}/signup", auth=MEMBER)
    def signup(app, req):
        body = req.body
        validate.only(body, {"member_id", "guest_name"})
        guest_name = validate.text(body, "guest_name", required=False,
                                   max_length=GUEST_NAME_LENGTH)
        with app.store.transaction() as state:
            now, trip, member = _begin(app, state, req, body, must_be_active=True)
            return bookings.sign_up(app, state, trip, member, guest_name, req.member["id"], now)

    @router.route("POST", "/trips/{id}/dropout", auth=MEMBER)
    def dropout(app, req):
        body = req.body
        validate.only(body, {"member_id"})
        with app.store.transaction() as state:
            now, trip, member = _begin(app, state, req, body)
            return bookings.drop_out(app, state, trip, member["id"], req.member["id"], now)

    @router.route("POST", "/trips/{id}/accept", auth=MEMBER)
    def accept(app, req):
        body = req.body
        validate.only(body, {"member_id"})
        with app.store.transaction() as state:
            now, trip, member = _begin(app, state, req, body, must_be_active=True)
            return bookings.accept(app, state, trip, member["id"], req.member["id"], now)

    @router.route("DELETE", "/trips/{id}/guest", auth=MEMBER)
    def remove_guest(app, req):
        body = req.body
        validate.only(body, {"member_id"})
        with app.store.transaction() as state:
            now, trip, member = _begin(app, state, req, body)
            return bookings.remove_guest(app, state, trip, member["id"], req.member["id"], now)
