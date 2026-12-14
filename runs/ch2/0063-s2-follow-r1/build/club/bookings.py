"""What a member (or an organiser on their behalf) does: sign up, accept, drop out."""

from . import members, trips, validate, waitlist
from .errors import Refused


def _subject_of(app, request):
    """Who the request is about, and whether an organiser is acting for them."""
    member_id = request.body.get("member_id")
    if member_id is None or member_id == request.member["id"]:
        return request.member, False
    if not request.member["organiser"]:
        raise Refused(403, "only an organiser can do that for someone else")
    return members.find(app, member_id), True


def _booking(app, trip_id, member_id):
    return app.db.execute(
        "SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", (trip_id, member_id)
    ).fetchone()


def _confirm(app, trip, member, by_organiser, kind, subject, news):
    opening = "An organiser has made a change for you. " if by_organiser else ""
    app.mail.queue(
        member["email"],
        kind,
        f"{subject}: {trip['title']}",
        f"Hello {member['name']},\n\n{opening}{news}\n\n"
        f"Trip: {trip['title']}, {app.mail.when(trip['starts_at'])}.",
    )


def _reply(app, trip_id, member_id):
    booking = trips.own_booking(app, trip_id, member_id)
    reply = {"status": booking["status"]}
    if booking["status"] == "waiting":
        reply["position"] = booking["position"]
    return 200, reply


def sign_up(app, request, trip_id):
    """Sign up, or change the guest on an existing booking.

    `guest_name` left out keeps any guest as it is; null or "" removes them.
    """
    trip = trips.find_open(app, trip_id, request.now)
    member, by_organiser = _subject_of(app, request)
    guest = None
    if request.body.get("guest_name") is not None:
        guest = validate.text(request.body["guest_name"], "guest_name", required=False) or None
    booking = _booking(app, trip_id, member["id"])

    if booking is None:
        wanted = 2 if guest else 1
        fits = waitlist.can_take_directly(app, trip, wanted, request.now)
        app.db.execute(
            "INSERT INTO bookings (trip_id, member_id, guest_name, status) VALUES (?, ?, ?, ?)",
            (trip_id, member["id"], guest, "going" if fits else "waiting"),
        )
        with_guest = f" with your guest {guest}" if guest else ""
        if fits:
            _confirm(app, trip, member, by_organiser, "signup", "You're going",
                     f"You have a place{with_guest}.")
        else:
            _confirm(app, trip, member, by_organiser, "waiting", "Waiting list",
                     f"You are on the waiting list{with_guest}.")
    elif "guest_name" in request.body and guest != booking["guest_name"]:
        adding = guest and not booking["guest_name"]
        if adding and booking["status"] == "going":
            if not waitlist.can_take_directly(app, trip, 1, request.now):
                raise Refused(409, "there is no place free for a guest, so nothing has changed")
        app.db.execute("UPDATE bookings SET guest_name = ? WHERE id = ?", (guest, booking["id"]))
        news = f"Your guest is now {guest}." if guest else "Your guest has been taken off."
        _confirm(app, trip, member, by_organiser, "guest", "Guest changed", news)
    # Otherwise they are already signed up as asked: just say where they stand.

    # Apply the waiting-list rules before reporting the result.
    waitlist.run_due(app, request.now)
    return _reply(app, trip_id, member["id"])


def accept(app, request, trip_id):
    """Take a free place from the waiting list."""
    trip = trips.find_open(app, trip_id, request.now)
    member, by_organiser = _subject_of(app, request)
    booking = _booking(app, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "you are not on the waiting list for this trip")
    if booking["status"] == "going":
        return _reply(app, trip_id, member["id"])
    free = waitlist.free_places(app, trip)
    late = waitlist.in_late_window(app, trip, request.now)
    if free < 1 or not (late or booking["offer_until"] is not None):
        raise Refused(409, "there is no place for you to accept just now")

    # A pair accepting the only free place leaves the guest behind.
    keep_guest = waitlist.size(booking) <= free
    waitlist.give_place(app, booking["id"], keep_guest)
    news = "You have a place."
    if booking["guest_name"]:
        news = (
            f"You and {booking['guest_name']} have places."
            if keep_guest
            else f"You have a place. There was none for {booking['guest_name']}."
        )
    _confirm(app, trip, member, by_organiser, "signup", "You're going", news)
    return _reply(app, trip_id, member["id"])


def drop_out(app, request, trip_id):
    trip = trips.find_open(app, trip_id, request.now)
    member, by_organiser = _subject_of(app, request)
    booking = _booking(app, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "not signed up for that trip")
    app.db.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
    news = "You are no longer signed up."
    if booking["guest_name"]:
        news = f"You and {booking['guest_name']} are no longer signed up."
    _confirm(app, trip, member, by_organiser, "dropout", "Dropped out", news)
    return 200, {}
