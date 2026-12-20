"""Places and the waiting list. The rules for who gets a free place all live in `settle`."""
from . import fields
from .errors import Refused, bad
from .times import DAY, HOUR, reminder_due


def size(booking):
    return 2 if booking["guest_name"] else 1


def taken(ctx, trip_id):
    return sum(size(b) for b in going(ctx, trip_id))


def going(ctx, trip_id):
    return ctx.all("SELECT * FROM bookings WHERE trip_id=? AND status='going' ORDER BY id", trip_id)


def waiting(ctx, trip_id):
    return ctx.all("SELECT * FROM bookings WHERE trip_id=? AND status='waiting' ORDER BY id", trip_id)


def booking_of(ctx, trip_id, member_id):
    return ctx.one("SELECT * FROM bookings WHERE trip_id=? AND member_id=?", trip_id, member_id)


def position(ctx, booking):
    return ctx.one("SELECT COUNT(*) FROM bookings WHERE trip_id=? AND status='waiting' AND id<=?",
                   booking["trip_id"], booking["id"])[0]


def is_late(ctx, trip):
    """In the late window places are no longer handed out, only offered."""
    return ctx.now >= trip["starts_at"] - ctx.config["late_window_hours"] * HOUR


def trip_row(ctx, trip_id):
    trip = ctx.one("SELECT * FROM trips WHERE id=?", trip_id)
    if trip is None:
        raise Refused("not_found", "There is no such trip.")
    return trip


def open_trip(ctx, trip_id):
    trip = trip_row(ctx, trip_id)
    if trip["cancelled"]:
        raise Refused("trip_cancelled", "This trip has been cancelled.")
    if ctx.now >= trip["starts_at"]:
        raise Refused("trip_started", "This trip has already started.")
    return trip


def member_row(ctx, member_id):
    return ctx.one("SELECT * FROM members WHERE id=?", member_id)


def acting_on(ctx, body):
    """The member a request is about: yourself, or for organisers anyone named by member_id."""
    member_id = body.get("member_id", ctx.user["id"])
    if not fields.is_id(member_id):
        raise bad("member_id must be a member's id number.")
    if member_id != ctx.user["id"] and not ctx.user["organiser"]:
        raise Refused("not_allowed", "Only an organiser can do that for someone else.")
    member = ctx.one("SELECT * FROM members WHERE id=? AND active=1", member_id)
    if member is None:
        raise Refused("not_found", "There is no such member.")
    return member


def status(ctx, trip, booking):
    """The reply to sign-up and drop-out."""
    if booking is None:
        return {"status": "not_going"}
    if booking["status"] == "going":
        return {"status": "going"}
    reply = {"status": "waiting", "position": position(ctx, booking)}
    if can_accept(ctx, trip, booking):
        reply["place_free"] = True
    return reply


def can_accept(ctx, trip, booking):
    return (booking["status"] == "waiting" and not trip["cancelled"]
            and ctx.now < trip["starts_at"] and is_late(ctx, trip)
            and trip["places"] - taken(ctx, trip["id"]) >= size(booking))


# Telling the trip's contacts

def contact_news(ctx, trip, news, about=None, kind="contact_news", always=False):
    """News that might need a phone call, in the last days before a trip."""
    if not always and ctx.now < trip["starts_at"] - ctx.config["contact_notice_days"] * DAY:
        return
    values = {"news": news, "member_name": about["name"] if about else ""}
    about_id = about["id"] if about else None
    people = [(c["email"], c["name"], c["id"]) for c in ctx.contacts(trip["id"])]
    for address, name, member_id in people or [(a, "there", None) for a in ctx.club_address()]:
        ctx.email(kind, address, member_id=member_id, about_id=about_id, trip=trip,
                  name=name, **values)


# Who gets a free place

def give_place(ctx, trip, booking, kind, action):
    ctx.run("UPDATE bookings SET status='going', told=0, could=0 WHERE id=?", booking["id"])
    member = member_row(ctx, booking["member_id"])
    ctx.tell(kind, member, trip)
    ctx.record(action, member["id"], trip["id"], automatic=action == "promoted")
    contact_news(ctx, trip, f"{member['name']} has been given a place from the waiting list.", member)


def withdraw_offer(ctx, trip, booking):
    ctx.tell("place_taken", member_row(ctx, booking["member_id"]), trip)
    ctx.run("UPDATE bookings SET told=0, could=0 WHERE id=?", booking["id"])


def settle(ctx, trip_id, freed=False):
    """Bring the waiting list up to date with the free places.

    Before the late window, people move up in order, passing over (not removing) anyone whose guest
    means they don't fit. In the late window they are offered the place and the first to accept gets
    it. `freed` means a place has just come free, so everyone waiting hears, even those who need two.
    """
    trip = trip_row(ctx, trip_id)
    if trip["cancelled"] or ctx.now >= trip["starts_at"]:
        return
    free = trip["places"] - taken(ctx, trip_id)
    if free > 0 and not is_late(ctx, trip):
        for booking in waiting(ctx, trip_id):
            if size(booking) <= free:
                free -= size(booking)
                give_place(ctx, trip, booking, "promoted", "promoted")
    if free <= 0:
        for booking in waiting(ctx, trip_id):
            if booking["told"]:
                withdraw_offer(ctx, trip, booking)
    if free <= 0 or not is_late(ctx, trip):
        ctx.run("UPDATE bookings SET told=0, could=0 WHERE trip_id=?", trip_id)
        ctx.run("UPDATE trips SET offer_since=NULL, offer_alerted=0 WHERE id=?", trip_id)
        return
    offered = False
    for booking in waiting(ctx, trip_id):
        fits = size(booking) <= free
        if (fits and not booking["could"]) or (freed and not booking["told"]):
            ctx.tell("place_offered", member_row(ctx, booking["member_id"]), trip)
            ctx.run("UPDATE bookings SET told=1, could=? WHERE id=?", fits, booking["id"])
            offered = True
        elif booking["could"] and not fits:
            withdraw_offer(ctx, trip, booking)
    if offered:
        if freed or trip["offer_since"] is None:
            contact_news(ctx, trip, "A free place is being offered to the waiting list.")
        ctx.run("UPDATE trips SET offer_since=COALESCE(offer_since, ?) WHERE id=?", ctx.now, trip_id)


# What members and organisers do

def sign_up(ctx, trip_id, body):
    member = acting_on(ctx, body)
    trip = open_trip(ctx, trip_id)
    guest = fields.text(body, "guest_name") if body.get("guest_name") is not None else ""
    booking = booking_of(ctx, trip_id, member["id"])
    if booking and (not guest or booking["guest_name"] == guest):
        return status(ctx, trip, booking)       # a second click changes nothing
    closes = ctx.config["signup_closes_hours"]  # 0: open until the start (see open_trip)
    if closes and trip["starts_at"] - ctx.now < closes * HOUR:
        raise Refused("signups_closed", "Sign-ups for this trip have closed.")
    if guest and (ctx.config["guest_limit"] < 1 or (booking and booking["guest_name"])):
        limit = ctx.config["guest_limit"]
        raise Refused("guest_limit", "Guests aren't allowed." if limit < 1 else
                      "You can bring only one guest per trip.")
    free = trip["places"] - taken(ctx, trip_id)
    # Late on, a free place belongs to the waiting list while anyone is on it.
    held = is_late(ctx, trip) and bool(waiting(ctx, trip_id))

    if booking:     # adding a guest
        if booking["status"] == "going" and (free < 1 or held):
            raise Refused("no_room_for_guest", "There isn't a place for a guest. "
                          "Your own booking is unchanged.")
        ctx.run("UPDATE bookings SET guest_name=?, could=CASE WHEN ? THEN 0 ELSE could END "
                "WHERE id=?", guest, free < 2, booking["id"])
        ctx.tell("guest_added", member, trip)
        ctx.record("guest_added", member["id"], trip_id)
    else:
        fits = free >= (2 if guest else 1) and not held
        limit = trip["reserve_limit"]
        if not fits and limit is not None and len(waiting(ctx, trip_id)) >= limit:
            raise Refused("waiting_list_full", "There is no waiting list for this trip."
                          if limit == 0 else "The waiting list for this trip is full.")
        ctx.run("INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?,?,?,?)",
                trip_id, member["id"], "going" if fits else "waiting", guest or None)
        new = booking_of(ctx, trip_id, member["id"])
        ctx.tell("going" if fits else "waiting", member, trip,
                 position="" if fits else position(ctx, new))
        ctx.record("signed_up", member["id"], trip_id)
    settle(ctx, trip_id)
    return status(ctx, trip_row(ctx, trip_id), booking_of(ctx, trip_id, member["id"]))


def drop_out(ctx, trip_id, body):
    member = acting_on(ctx, body)
    trip = open_trip(ctx, trip_id)
    guest_only = fields.flag(body, "guest_only")
    booking = booking_of(ctx, trip_id, member["id"])
    if booking is None or (guest_only and not booking["guest_name"]):
        return status(ctx, trip, booking)
    was_going = booking["status"] == "going"
    if guest_only:
        ctx.run("UPDATE bookings SET guest_name=NULL WHERE id=?", booking["id"])
        ctx.tell("guest_removed", member, trip)
        ctx.record("guest_removed", member["id"], trip_id)
    else:
        ctx.run("DELETE FROM bookings WHERE id=?", booking["id"])
        ctx.tell("dropped_out", member, trip)
        ctx.record("dropped_out", member["id"], trip_id)
        where = "the trip" if was_going else "the waiting list"
        contact_news(ctx, trip, f"{member['name']} has dropped out of {where}.", member)
    settle(ctx, trip_id, freed=was_going)
    return status(ctx, trip_row(ctx, trip_id), booking_of(ctx, trip_id, member["id"]))


def accept(ctx, trip_id, body):
    """Take a place offered late on. The first to do so gets it."""
    member = acting_on(ctx, body)
    trip = open_trip(ctx, trip_id)
    booking = booking_of(ctx, trip_id, member["id"])
    if booking and booking["status"] == "going":
        return {"status": "going"}
    if booking is None:
        raise Refused("not_waiting", "You aren't on the waiting list for this trip.")
    if not can_accept(ctx, trip, booking):
        raise Refused("place_gone", "Sorry, there isn't a free place for you now. "
                      "You're still on the waiting list.")
    give_place(ctx, trip, booking, "going", "accepted")
    settle(ctx, trip_id)
    return {"status": "going"}


def release_all(ctx, member_id):
    """Free a removed member's places on trips still to come."""
    rows = ctx.all("SELECT b.* FROM bookings b JOIN trips t ON t.id=b.trip_id "
                   "WHERE b.member_id=? AND t.starts_at>?", member_id, ctx.now)  # cancelled ones may reopen
    for booking in rows:
        ctx.run("DELETE FROM bookings WHERE id=?", booking["id"])
        ctx.record("dropped_out", member_id, booking["trip_id"])
        settle(ctx, booking["trip_id"], freed=booking["status"] == "going")


# Things that happen because the time has come

def send_reminders(ctx, trip):
    config = ctx.config
    if ctx.now < reminder_due(trip["starts_at"], config["reminder_days"], config["reminder_hour"],
                              config["zone"]):
        return
    for booking in going(ctx, trip["id"]):
        added = ctx.run("INSERT OR IGNORE INTO reminders VALUES (?,?)",
                        trip["id"], booking["member_id"]).rowcount
        if added:
            ctx.tell("reminder", member_row(ctx, booking["member_id"]), trip)


def alert_empty_place(ctx, trip):
    """Tell the contacts if an offered place is still empty shortly before the start."""
    alert_at = trip["starts_at"] - ctx.config["empty_place_alert_hours"] * HOUR
    if (trip["offer_alerted"] or trip["offer_since"] is None or ctx.now < alert_at
            or trip["offer_since"] > alert_at or trip["places"] <= taken(ctx, trip["id"])):
        return
    contact_news(ctx, trip, "", kind="empty_place", always=True)
    ctx.run("UPDATE trips SET offer_alerted=1 WHERE id=?", trip["id"])


def run_due(ctx):
    for row in ctx.all("SELECT id FROM trips WHERE cancelled=0 AND starts_at>?", ctx.now):
        settle(ctx, row["id"])
        trip = trip_row(ctx, row["id"])
        send_reminders(ctx, trip)
        alert_empty_place(ctx, trip)
