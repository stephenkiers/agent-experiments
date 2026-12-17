"""Who gets a place: sign-ups, drop-outs, guests and the waiting list.

Every function runs inside a store transaction. `ctx` carries the database,
the settings and the time of the request.
"""
from datetime import timedelta

from . import clock, mail
from .errors import Refused


def seats(booking):
    return 2 if booking["guest_name"] else 1


def get_trip(ctx, trip_id):
    trip = ctx.db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if trip is None:
        raise Refused(404, "There is no such trip.")
    return trip


def of_trip(ctx, trip_id, status):
    """Bookings with the given status in queue order, with member details."""
    return ctx.db.execute(
        "SELECT b.*, m.name, m.email, m.phone FROM bookings b "
        "JOIN members m ON m.id = b.member_id "
        "WHERE b.trip_id = ? AND b.status = ? ORDER BY b.id", (trip_id, status)).fetchall()


def find(ctx, trip_id, member_id):
    return ctx.db.execute("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                          (trip_id, member_id)).fetchone()


def places_taken(ctx, trip_id):
    return sum(seats(b) for b in of_trip(ctx, trip_id, "going"))


def free_places(ctx, trip_id):
    """Negative if an organiser has cut the places below the number going."""
    return get_trip(ctx, trip_id)["places"] - places_taken(ctx, trip_id)


def started(ctx, trip):
    return ctx.now >= clock.parse(trip["starts_at"])


def in_late_window(ctx, trip):
    """In the last hours nobody is moved up; people accept a place instead."""
    window = timedelta(hours=ctx.config.late_window_hours)
    return ctx.now >= clock.parse(trip["starts_at"]) - window


def require_open(ctx, trip):
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled.")
    if started(ctx, trip):
        raise Refused(409, "This trip has already started.")


def position(ctx, trip_id, member_id):
    ids = [b["member_id"] for b in of_trip(ctx, trip_id, "waiting")]
    return ids.index(member_id) + 1


def status_of(ctx, trip_id, member_id):
    if find(ctx, trip_id, member_id)["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position(ctx, trip_id, member_id)}


def someone_waiting_could_take(ctx, trip_id, free):
    return any(seats(b) <= free for b in of_trip(ctx, trip_id, "waiting"))


def offer(ctx, trip, member):
    mail.about_trip(
        ctx.db, ctx.config, member, trip, "offer", "A place is free",
        "A place has come free on a trip you are waiting for. It is not given out "
        "automatically this close to the start: the first person to accept it gets it. "
        "Please accept in the club's sign-up service if you can come.")


def settle(ctx, trip_id, free_before):
    """Deal with free places after a change. `free_before` is from before it."""
    trip = get_trip(ctx, trip_id)
    if trip["cancelled"] or started(ctx, trip):
        return
    free = free_places(ctx, trip_id)
    waiting = of_trip(ctx, trip_id, "waiting")
    if in_late_window(ctx, trip):
        if free > free_before:
            for booking in waiting:
                if seats(booking) <= free:
                    offer(ctx, trip, booking)
        return
    for booking in waiting:
        # A member with a guest who does not fit keeps their turn; others pass.
        if seats(booking) <= free:
            free -= seats(booking)
            ctx.db.execute("UPDATE bookings SET status = 'going' WHERE id = ?", (booking["id"],))
            mail.about_trip(ctx.db, ctx.config, booking, trip, "place", "You have a place",
                            "A place came free and it is now yours. If you can no longer "
                            "come, please drop out so someone else can.")


def sign_up(ctx, trip_id, member, guest_name, by_organiser=False):
    """Book a member. `guest_name` is None for no guest."""
    trip = get_trip(ctx, trip_id)
    require_open(ctx, trip)
    free = free_places(ctx, trip_id)
    needed = 2 if guest_name else 1
    late = in_late_window(ctx, trip)
    # Late on, a newcomer must not walk past people who were asked to accept.
    queue_first = late and someone_waiting_could_take(ctx, trip_id, free)
    status = "going" if needed <= free and not queue_first else "waiting"
    ctx.db.execute(
        "INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
        (trip_id, member["id"], status, guest_name))

    who = "An organiser has" if by_organiser else "You have"
    guest = f" with your guest {guest_name}" if guest_name else ""
    if status == "going":
        mail.about_trip(ctx.db, ctx.config, member, trip, "signup", "You are going",
                        f"{who} signed you up{guest}. You have a place.")
    else:
        mail.about_trip(ctx.db, ctx.config, member, trip, "waiting", "You are on the waiting list",
                        f"{who} put you{guest} on the waiting list, at position "
                        f"{position(ctx, trip_id, member['id'])}.")
        if late and needed <= free:
            offer(ctx, trip, member)
    return status_of(ctx, trip_id, member["id"])


def change_guest(ctx, trip_id, member, guest_name, by_organiser=False):
    """Add, rename or (with None) remove the guest on an existing booking."""
    trip = get_trip(ctx, trip_id)
    require_open(ctx, trip)
    booking = find(ctx, trip_id, member["id"])
    if booking["guest_name"] == guest_name:
        return status_of(ctx, trip_id, member["id"])
    free = free_places(ctx, trip_id)
    if guest_name and not booking["guest_name"]:
        if free < 1:
            raise Refused(409, "The trip is full, so a guest cannot be added. "
                               "Your own booking has not changed.")
        if (booking["status"] == "going" and in_late_window(ctx, trip)
                and someone_waiting_could_take(ctx, trip_id, free)):
            raise Refused(409, "People are waiting for the free place, so a guest cannot "
                               "be added. Your own booking has not changed.")
    ctx.db.execute("UPDATE bookings SET guest_name = ? WHERE id = ?", (guest_name, booking["id"]))
    who = "An organiser has" if by_organiser else "You have"
    change = f"set your guest to {guest_name}" if guest_name else "removed your guest"
    mail.about_trip(ctx.db, ctx.config, member, trip, "guest", "Your booking has changed",
                    f"{who} {change}.")
    settle(ctx, trip_id, free)
    # A waiting pair that becomes one person may now be able to take a free place.
    if (booking["status"] == "waiting" and booking["guest_name"] and not guest_name
            and in_late_window(ctx, trip) and free >= 1):
        offer(ctx, trip, member)
    return status_of(ctx, trip_id, member["id"])


def drop_out(ctx, trip_id, member, by_organiser=False):
    trip = get_trip(ctx, trip_id)
    require_open(ctx, trip)
    booking = find(ctx, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "Not signed up for this trip.")
    free = free_places(ctx, trip_id)
    ctx.db.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
    who = "An organiser has" if by_organiser else "You have"
    guest = " and your guest" if booking["guest_name"] else ""
    where = "the trip" if booking["status"] == "going" else "the waiting list"
    mail.about_trip(ctx.db, ctx.config, member, trip, "dropout", "You have dropped out",
                    f"{who} taken you{guest} off {where}.")
    settle(ctx, trip_id, free)


def accept(ctx, trip_id, member):
    """Take a free place from the waiting list. The first to ask gets it."""
    trip = get_trip(ctx, trip_id)
    require_open(ctx, trip)
    booking = find(ctx, trip_id, member["id"])
    if booking is None:
        raise Refused(409, "Not on the waiting list for this trip.")
    if booking["status"] == "waiting":
        if seats(booking) > free_places(ctx, trip_id):
            raise Refused(409, "Sorry, there is no free place to accept.")
        ctx.db.execute("UPDATE bookings SET status = 'going' WHERE id = ?", (booking["id"],))
        mail.about_trip(ctx.db, ctx.config, member, trip, "place", "You have a place",
                        "Your place is confirmed.")
    return {"status": "going"}
