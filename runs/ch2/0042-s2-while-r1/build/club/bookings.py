"""Places and the waiting list.

A booking is one member plus, optionally, one guest. It has a place or is
waiting as a whole. The rules:

* Freed places go straight to the first waiting booking that fits (a pair that
  doesn't fit keeps its turn while a single person behind it goes).
* In the last `late_window_hours` they are not given out: everyone waiting is
  emailed and the first to accept gets the place.
* Nobody new takes a place that someone already waiting could use.
* An over-full trip (places reduced) keeps everyone and takes no more.
"""
from datetime import timedelta

from . import clock, messages, validate
from .errors import Refused, conflict, not_found

SELECT = ("SELECT bookings.*, members.name, members.email, members.phone "
          "FROM bookings JOIN members ON members.id = member_id ")


def seats(booking):
    return 2 if booking["guest_name"] else 1


def of_trip(conn, trip_id, going):
    return conn.execute(SELECT + "WHERE trip_id = ? AND going = ? ORDER BY bookings.id",
                        (trip_id, going)).fetchall()


def find(conn, trip_id, member_id):
    return conn.execute(SELECT + "WHERE trip_id = ? AND member_id = ?",
                        (trip_id, member_id)).fetchone()


def places_taken(conn, trip_id):
    return sum(seats(b) for b in of_trip(conn, trip_id, True))


def free_places(conn, trip):
    """Negative if the trip is over-full."""
    return trip["places"] - places_taken(conn, trip["id"])


def waiting_position(conn, booking):
    ids = [b["id"] for b in of_trip(conn, booking["trip_id"], False)]
    return ids.index(booking["id"]) + 1


def has_started(ctx, trip):
    return ctx.clock.now() >= clock.parse(trip["starts_at"])


def in_late_window(ctx, trip):
    window = timedelta(hours=ctx.config.late_window_hours)
    return ctx.clock.now() >= clock.parse(trip["starts_at"]) - window


def _someone_waiting_fits(conn, trip, free):
    return any(seats(b) <= free for b in of_trip(conn, trip["id"], False))


def refill(ctx, conn, trip, free_before):
    """Pass on any free places. Call after anything that may have freed some.

    `free_before` is free_places() before the change, so that late offers are
    only sent when something has actually come free.
    """
    if trip["cancelled"] or has_started(ctx, trip):
        return
    free = free_places(conn, trip)
    waiting = of_trip(conn, trip["id"], False)
    if in_late_window(ctx, trip):
        if free > max(free_before, 0):
            for booking in waiting:
                messages.place_offered(ctx, conn, trip, booking, free)
        return
    for booking in waiting:
        if seats(booking) <= free:
            _give_place(ctx, conn, trip, booking)
            free -= seats(booking)


def _give_place(ctx, conn, trip, booking):
    conn.execute("UPDATE bookings SET going = 1 WHERE id = ?", (booking["id"],))
    messages.going(ctx, conn, trip, booking)


def _require_open(ctx, trip):
    if trip["cancelled"]:
        raise conflict("this trip has been cancelled")
    if has_started(ctx, trip):
        raise conflict("this trip has already started")


def _subject_member(conn, user, body):
    """Who the call is about: the caller, or `member_id` if an organiser sends it."""
    member_id = body.get("member_id")
    if member_id is None or member_id == user["id"]:
        return user["id"]
    if not user["organiser"]:
        raise Refused("only an organiser can do that for someone else", 403)
    if type(member_id) is not int or not 0 < member_id < 2**63 or not conn.execute(
            "SELECT 1 FROM members WHERE id = ? AND active", (member_id,)).fetchone():
        raise not_found("member")
    return member_id


def _status(conn, booking):
    if booking["going"]:
        return {"status": "going"}
    return {"status": "waiting", "position": waiting_position(conn, booking)}


def sign_up(ctx, conn, user, body, trip):
    """Book a place; repeating it with `guest_name` adds (or renames) a guest."""
    _require_open(ctx, trip)
    member_id = _subject_member(conn, user, body)
    guest = validate.text(body, "guest_name", required=False) or None
    booking = find(conn, trip["id"], member_id)
    if booking:
        return 200, _change_guest(ctx, conn, trip, booking, guest)

    free = free_places(conn, trip)
    needed = 2 if guest else 1
    going = needed <= free and not _someone_waiting_fits(conn, trip, free)
    conn.execute("INSERT INTO bookings (trip_id, member_id, guest_name, going) "
                 "VALUES (?, ?, ?, ?)", (trip["id"], member_id, guest, going))
    booking = find(conn, trip["id"], member_id)
    result = _status(conn, booking)
    if going:
        messages.going(ctx, conn, trip, booking)
    else:
        messages.waiting(ctx, conn, trip, booking, result["position"])
        if in_late_window(ctx, trip) and needed <= free:
            messages.place_offered(ctx, conn, trip, booking, free)
    return 200, result


def _change_guest(ctx, conn, trip, booking, guest):
    if not guest or guest == booking["guest_name"]:
        return _status(conn, booking)  # a repeated sign-up changes nothing
    adding = not booking["guest_name"]
    if adding and booking["going"]:
        free = free_places(conn, trip)
        if free < 1 or _someone_waiting_fits(conn, trip, free):
            raise conflict("there is no place for a guest; you still have your own")
    conn.execute("UPDATE bookings SET guest_name = ? WHERE id = ?", (guest, booking["id"]))
    booking = find(conn, trip["id"], booking["member_id"])
    result = _status(conn, booking)
    if booking["going"]:
        messages.going(ctx, conn, trip, booking)
    else:
        messages.waiting(ctx, conn, trip, booking, result["position"])
    return result


def accept(ctx, conn, user, body, trip):
    """Take a place offered in the late window."""
    _require_open(ctx, trip)
    booking = find(conn, trip["id"], _subject_member(conn, user, body))
    if not booking:
        raise conflict("you are not on the waiting list for this trip")
    if not booking["going"]:
        if seats(booking) > free_places(conn, trip):
            raise conflict("sorry, there is no place free for you")
        _give_place(ctx, conn, trip, booking)
    return 200, {"status": "going"}


def drop_out(ctx, conn, user, body, trip):
    """Leave a trip, or with `guest_only` remove just the guest."""
    _require_open(ctx, trip)
    booking = find(conn, trip["id"], _subject_member(conn, user, body))
    if not booking:
        raise conflict("not signed up for this trip")
    free_before = free_places(conn, trip)
    if validate.flag(body, "guest_only"):
        if not booking["guest_name"]:
            raise conflict("there is no guest on this booking")
        conn.execute("UPDATE bookings SET guest_name = NULL WHERE id = ?", (booking["id"],))
        messages.guest_removed(ctx, conn, trip, booking)
    else:
        conn.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
        messages.dropped_out(ctx, conn, trip, booking)
        if in_late_window(ctx, trip):
            _tell_contacts(ctx, conn, trip, booking, user)
    refill(ctx, conn, trip, free_before)
    return 200, {}


def _tell_contacts(ctx, conn, trip, booking, actor):
    contacts = conn.execute(
        "SELECT members.* FROM contacts JOIN members ON members.id = member_id "
        "WHERE trip_id = ? AND active AND members.id != ?", (trip["id"], actor["id"]))
    for organiser in contacts.fetchall():
        messages.late_dropout(ctx, conn, trip, organiser, booking)


def release_future_places(ctx, conn, member_id):
    """Take a removed member off trips that haven't started, without emailing them."""
    trips = conn.execute(
        "SELECT trips.* FROM trips JOIN bookings ON trip_id = trips.id "
        "WHERE member_id = ? AND starts_at > ?",
        (member_id, clock.format(ctx.clock.now()))).fetchall()
    for trip in trips:
        free_before = free_places(conn, trip)
        conn.execute("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?",
                     (trip["id"], member_id))
        refill(ctx, conn, trip, free_before)
