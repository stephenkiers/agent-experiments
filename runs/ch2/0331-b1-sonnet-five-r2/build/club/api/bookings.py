"""Signing up, dropping out, accepting an offered place and removing a guest.

The rules are in booking.py. Each call replies with where the member now stands,
so a repeat (a second click) succeeds and changes nothing. An organiser may act
for someone else by passing member_id.
"""
from .. import trips
from ..booking import Bookings
from ..errors import Refusal
from ..web import MEMBER

MAX_GUEST_NAME = 200


def _member(request):
    """Whose booking this is: the caller's, or for organisers member_id's."""
    member_id = request.body.get("member_id")
    if member_id is None:
        return request.member
    if type(member_id) is not int or not 0 < member_id < 2 ** 63:
        raise Refusal("invalid_input", "member_id must be a member's id.")
    if member_id != request.member["id"] and not request.member["organiser"]:
        raise Refusal("not_allowed", "Only organisers can act for another member.")
    member = request.db.execute("SELECT * FROM members WHERE id = ? AND active = 1", (member_id,)).fetchone()
    if member is None:
        raise Refusal("not_found", "There is no such current member.")
    return member


def _guest_name(value):
    """None if no guest was asked for (null and "" both mean that)."""
    if value is None or value == "":
        return None
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > MAX_GUEST_NAME:
        raise Refusal("invalid_input", f"guest_name must be a name of up to {MAX_GUEST_NAME} characters.")
    return value.strip()


def register(app):
    bookings = app.bookings = Bookings(app)

    def endpoint(action):
        """action(request, trip, member) does the work; the reply is the same for all."""
        def handle(request):
            member = _member(request)
            trip = trips.open_trip(request.db, request.params["id"], request.now)
            action(request, trip, member)
            return bookings.status(request.db, trip["id"], member["id"])
        return handle

    def sign_up(request, trip, member):
        guest_name = _guest_name(request.body.get("guest_name"))
        bookings.sign_up(request.db, trip, request.member, member, guest_name, request.now)

    def drop_out(request, trip, member):
        bookings.drop_out(request.db, trip, request.member, member, request.now)

    def accept(request, trip, member):
        bookings.accept(request.db, trip, request.member, member, request.now)

    def remove_guest(request, trip, member):
        bookings.remove_guest(request.db, trip, request.member, member, request.now)

    app.router.add("POST", "/trips/{id}/signup", endpoint(sign_up), MEMBER)
    app.router.add("POST", "/trips/{id}/dropout", endpoint(drop_out), MEMBER)
    app.router.add("POST", "/trips/{id}/accept", endpoint(accept), MEMBER)
    app.router.add("DELETE", "/trips/{id}/guest", endpoint(remove_guest), MEMBER)
    app.on_switched_off.append(bookings.release_member)
