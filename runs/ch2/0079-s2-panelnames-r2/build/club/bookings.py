"""Who has a place, who is waiting, and every rule about moving between the two.

A booking is one member, with or without a guest; the two always have the same
status. After any change, call settle() so free places are passed on.
"""
from .errors import Refused
from .mail import contacts_of
from .text import line


# ---- looking ----------------------------------------------------------------

def size(booking):
    return 1 if booking["guest_name"] is None else 2


def get_trip(ctx, trip_id):
    trip = ctx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise Refused("not_found", "There is no such trip.")
    return trip


def booking_of(ctx, trip_id, member_id):
    return ctx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                   trip_id, member_id)


def bookings_with(ctx, trip_id, status):
    """Bookings of one status with their members, oldest first."""
    return ctx.all("SELECT b.*, m.name, m.phone, m.hidden, m.erased FROM bookings b"
                   " JOIN members m ON m.id = b.member_id"
                   " WHERE b.trip_id = ? AND b.status = ? ORDER BY b.id", trip_id, status)


def places_taken(ctx, trip_id):
    return sum(size(b) for b in bookings_with(ctx, trip_id, "going"))


def free_places(ctx, trip):
    """Negative when an organiser has cut the places below those already going."""
    return trip["places"] - places_taken(ctx, trip["id"])


def is_open(ctx, trip):
    return not trip["cancelled"] and trip["starts_at"] > ctx.now


def is_late(ctx, trip):
    """In the late window a freed place is offered round, not handed out."""
    return ctx.now >= trip["starts_at"] - ctx.config.late_window_hours * 3600


def position_of(ctx, booking):
    return ctx.one("SELECT COUNT(*) AS n FROM bookings WHERE trip_id = ? AND status = 'waiting'"
                   " AND id <= ?", booking["trip_id"], booking["id"])["n"]


def can_accept(ctx, trip, booking):
    return (booking["status"] == "waiting" and is_open(ctx, trip) and is_late(ctx, trip)
            and size(booking) <= free_places(ctx, trip))


def state_of(ctx, trip, member_id):
    """The `me` object shown with a trip."""
    booking = booking_of(ctx, trip["id"], member_id)
    if booking is None:
        return {"status": "none"}
    if booking["status"] == "going":
        return {"status": "going"}
    if can_accept(ctx, trip, booking):
        return {"status": "offered"}
    return {"status": "waiting", "position": position_of(ctx, booking)}


def reply_for(ctx, trip, member_id):
    """The reply to a sign-up or drop-out."""
    booking = booking_of(ctx, trip["id"], member_id)
    if booking is None:
        return {"status": "not_going"}
    if booking["status"] == "going":
        return {"status": "going"}
    reply = {"status": "waiting", "position": position_of(ctx, booking)}
    if can_accept(ctx, trip, booking):
        reply["place_free"] = True
    return reply


# ---- telling people ---------------------------------------------------------

def _member(ctx, member_id):
    return ctx.one("SELECT * FROM members WHERE id = ?", member_id)


def tell(ctx, mailer, kind, trip, member_id, **values):
    member = _member(ctx, member_id)
    if member["active"]:
        mailer.queue(ctx, kind, member["email"], {"name": member["name"], **values},
                     member_id=member_id, trip=trip)


def tell_contacts(ctx, mailer, kind, trip, news, member_name=""):
    """Email a trip's contacts, or the club address if it has none."""
    recipients = [row["email"] for row in contacts_of(ctx, trip["id"])]
    if not recipients and ctx.config.club_contact:
        recipients = [ctx.config.club_contact]
    for to in recipients:
        mailer.queue(ctx, kind, to, {"name": "organiser", "news": news,
                                     "member_name": member_name}, trip=trip)


def late_news(ctx, mailer, trip, news, member_name=""):
    """Contacts hear of changes close to a trip, so they can phone people."""
    if ctx.now >= trip["starts_at"] - ctx.config.contact_notice_days * 86400:
        tell_contacts(ctx, mailer, "contact_news", trip, news, member_name)


# ---- passing places on ------------------------------------------------------

def _give_place(ctx, booking):
    ctx.run("UPDATE bookings SET status = 'going', offered = 0 WHERE id = ?", booking["id"])


def settle(ctx, mailer, trip_id):
    """Bring the waiting list up to date with the number of free places.

    Outside the late window, give places out in order, passing over (but not
    moving) a member and guest who do not both fit. Inside it, offer them to
    everyone who would fit, and tell those for whom the offer has gone.
    """
    trip = get_trip(ctx, trip_id)
    if not is_open(ctx, trip):
        return
    free = free_places(ctx, trip)
    waiting = bookings_with(ctx, trip_id, "waiting")

    if not is_late(ctx, trip):
        for booking in waiting:
            if booking["offered"]:
                ctx.run("UPDATE bookings SET offered = 0 WHERE id = ?", booking["id"])
            if size(booking) <= free:
                free -= size(booking)
                _give_place(ctx, booking)
                ctx.record(None, "promoted", booking["member_id"], trip_id)
                tell(ctx, mailer, "promoted", trip, booking["member_id"])
                late_news(ctx, mailer, trip,
                          f"{booking['name']} has been given a place from the waiting list.",
                          booking["name"])
        return

    newly_offered = []
    for booking in waiting:
        fits = size(booking) <= free
        if fits == bool(booking["offered"]):
            continue
        ctx.run("UPDATE bookings SET offered = ? WHERE id = ?", int(fits), booking["id"])
        tell(ctx, mailer, "place_offered" if fits else "place_taken", trip, booking["member_id"])
        if fits:
            newly_offered.append(booking["name"])
    if newly_offered:
        ctx.run("UPDATE trips SET place_was_offered = 1 WHERE id = ?", trip_id)
        names = ", ".join(newly_offered)
        late_news(ctx, mailer, trip, f"A free place has been offered to: {names}.", names)


# ---- what members (or organisers for them) ask for --------------------------

def _check_open(ctx, trip):
    if trip["starts_at"] <= ctx.now:
        raise Refused("trip_started", "This trip has already started.")
    if trip["cancelled"]:
        raise Refused("trip_cancelled", "This trip has been cancelled.")


def _by_organiser(actor, member):
    return "" if actor["id"] == member["id"] else "An organiser made this change for you."


def sign_up(ctx, mailer, actor, member, trip_id, guest_name):
    trip = get_trip(ctx, trip_id)
    _check_open(ctx, trip)
    if guest_name is not None:
        guest_name = line(guest_name, "guest_name", limit=100)
        if ctx.config.guest_limit < 1:
            raise Refused("guest_limit", "Guests cannot be brought on trips at the moment.")

    booking = booking_of(ctx, trip_id, member["id"])
    note = _by_organiser(actor, member)
    if booking is not None:
        if guest_name is not None and guest_name != booking["guest_name"]:
            _add_guest(ctx, mailer, actor, trip, booking, guest_name, note)
        return reply_for(ctx, trip, member["id"])

    party = 1 if guest_name is None else 2
    fits = party <= free_places(ctx, trip)
    # Late on, a free place is kept for whoever is already waiting.
    if is_late(ctx, trip) and bookings_with(ctx, trip_id, "waiting"):
        fits = False
    status = "going" if fits else "waiting"
    ctx.run("INSERT INTO bookings (trip_id, member_id, guest_name, status) VALUES (?,?,?,?)",
            trip_id, member["id"], guest_name, status)
    ctx.record(actor["id"], "signed_up", member["id"], trip_id)
    if guest_name is not None:
        note = f"Your guest: {guest_name}. {note}"
    extra = {}
    if status == "waiting":
        extra["position"] = position_of(ctx, booking_of(ctx, trip_id, member["id"]))
    tell(ctx, mailer, status, trip, member["id"], news=note, **extra)
    settle(ctx, mailer, trip_id)
    return reply_for(ctx, trip, member["id"])


def _add_guest(ctx, mailer, actor, trip, booking, guest_name, note):
    if booking["guest_name"] is not None:
        raise Refused("guest_limit", "Only one guest can be brought, and you already have one.")
    if booking["status"] == "going":
        free = free_places(ctx, trip)
        someone_could_use_it = any(size(b) <= free
                                   for b in bookings_with(ctx, trip["id"], "waiting"))
        if free < 1 or someone_could_use_it:
            raise Refused("no_room_for_guest", "There is no room for a guest on this trip. "
                                               "Your own place has not changed.")
    # An offer already made stands only if both of them would fit.
    offered = booking["offered"] and free_places(ctx, trip) >= 2
    ctx.run("UPDATE bookings SET guest_name = ?, offered = ? WHERE id = ?",
            guest_name, int(offered), booking["id"])
    ctx.record(actor["id"], "guest_added", booking["member_id"], trip["id"])
    tell(ctx, mailer, "guest_added", trip, booking["member_id"],
         news=f"Your guest: {guest_name}. {note}")
    settle(ctx, mailer, trip["id"])


def drop_out(ctx, mailer, actor, member, trip_id, guest_only=False):
    """Dropping out when not on the trip succeeds and changes nothing."""
    trip = get_trip(ctx, trip_id)
    _check_open(ctx, trip)
    booking = booking_of(ctx, trip_id, member["id"])
    if booking is None or (guest_only and booking["guest_name"] is None):
        return reply_for(ctx, trip, member["id"])

    name = member["name"]
    if guest_only:
        ctx.run("UPDATE bookings SET guest_name = NULL WHERE id = ?", booking["id"])
        action, kind, news = "guest_removed", "guest_removed", f"{name} is no longer bringing a guest."
    else:
        ctx.run("DELETE FROM bookings WHERE id = ?", booking["id"])
        action, kind, news = "dropped_out", "dropped_out", f"{name} has dropped out."
    ctx.record(actor["id"], action, member["id"], trip_id)
    tell(ctx, mailer, kind, trip, member["id"], news=_by_organiser(actor, member))
    late_news(ctx, mailer, trip, news, name)
    settle(ctx, mailer, trip_id)
    return reply_for(ctx, trip, member["id"])


def accept(ctx, mailer, actor, member, trip_id):
    """Take a late free place. First come, first served."""
    trip = get_trip(ctx, trip_id)
    _check_open(ctx, trip)
    booking = booking_of(ctx, trip_id, member["id"])
    if booking is None:
        raise Refused("not_waiting", "You are not on the waiting list for this trip.")
    if booking["status"] == "going":
        return {"status": "going"}
    if size(booking) > free_places(ctx, trip):
        raise Refused("place_gone", "Sorry, there is no longer a free place for you. "
                                    "You are still on the waiting list.")
    _give_place(ctx, booking)
    ctx.record(actor["id"], "accepted", member["id"], trip_id)
    tell(ctx, mailer, "going", trip, member["id"], news=_by_organiser(actor, member))
    late_news(ctx, mailer, trip, f"{member['name']} has taken a free place.", member["name"])
    settle(ctx, mailer, trip_id)
    return {"status": "going"}
