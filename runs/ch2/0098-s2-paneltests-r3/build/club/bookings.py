"""Signing up, dropping out, guests and accepting a place."""
from . import places, validate
from .errors import Invalid, Refused

# Mail about a booking that stops being true when the person drops out.
_BOOKING_MAIL = ["confirmed", "waiting", "promoted", "accepted", "offer", "offer_withdrawn",
                 "place_open", "reminder", "guest_added", "guest_removed", "time_changed"]


def open_trip(ctx, trip_id):
    trip = ctx.trip(trip_id)
    if trip["cancelled"]:
        raise Refused("This trip has been cancelled.")
    if ctx.started(trip):
        raise Refused("This trip has already started.")
    return trip


def status(ctx, trip_id, member_id):
    entry = places.booking(ctx, trip_id, member_id)
    if entry["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": places.position(ctx, trip_id, member_id)}


def sign_up(ctx, actor, member, trip_id, body):
    trip = open_trip(ctx, trip_id)
    guest = body.get("guest_name")
    if guest is not None:
        guest = validate.text(guest, "A guest must be given a name, and only one guest is allowed.")
    if "guests" in body:
        raise Invalid("Only one guest is allowed: give their name as guest_name.")
    entry = places.booking(ctx, trip_id, member["id"])
    if entry:
        if guest is not None and guest != entry["guest"]:
            _set_guest(ctx, actor, member, trip, entry, guest)
    else:
        _join(ctx, actor, member, trip, guest)
    places.announce(ctx, trip_id)
    return status(ctx, trip_id, member["id"])


def _join(ctx, actor, member, trip, guest):
    trip_id, member_id = trip["id"], member["id"]
    nobody_waiting = not places.waiting(ctx, trip_id)
    ctx.run("INSERT INTO bookings (trip_id, member_id, guest, status) VALUES (?, ?, ?, 'waiting')",
            trip_id, member_id, guest)
    if ctx.is_late(trip):
        entry = places.booking(ctx, trip_id, member_id)
        if nobody_waiting and places.size(entry) <= places.free(ctx, trip):
            places.give_place(ctx, entry)
    else:
        places.settle_places(ctx, trip_id, quiet=member_id)

    entry = places.booking(ctx, trip_id, member_id)
    values = dict(on_behalf=actor["id"] != member_id,
                  guest_line=" (with your guest %s)" % guest if guest else "")
    if entry["status"] == "going":
        ctx.log("signed_up", actor["id"], member_id, trip_id)
        ctx.mail("confirmed", member_id, trip, **values)
    else:
        ctx.log("joined_waiting_list", actor["id"], member_id, trip_id)
        ctx.mail("waiting", member_id, trip,
                 position=places.position(ctx, trip_id, member_id), **values)
        if ctx.is_late(trip) and places.free(ctx, trip) > 0:
            places.send_place_open(ctx, trip, entry)


def _set_guest(ctx, actor, member, trip, entry, guest):
    """Adds a guest to a booking, or corrects the guest's name."""
    adding = entry["guest"] is None
    going = entry["status"] == "going"
    if adding and going:
        spare = places.unheld(ctx, trip)
        if spare < 1 or (ctx.is_late(trip) and places.waiting(ctx, trip["id"])):
            raise Refused("No place is free for a guest, so your booking is unchanged.")
    ctx.run("UPDATE bookings SET guest = ? WHERE id = ?", guest, entry["id"])
    action = "guest_added" if adding else "guest_renamed"
    ctx.log(action, actor["id"], member["id"], trip["id"])
    places.settle_places(ctx, trip["id"])
    name = "guest_added" if going else "guest_added_waiting"
    ctx.mail(name if adding else "guest_renamed", member["id"], trip,
             guest=guest, on_behalf=actor["id"] != member["id"])


def remove_guest(ctx, actor, member, trip_id):
    trip = open_trip(ctx, trip_id)
    entry = places.booking(ctx, trip_id, member["id"])
    if not entry or entry["guest"] is None:
        raise Refused("There is no guest on this booking.")
    ctx.run("UPDATE bookings SET guest = NULL WHERE id = ?", entry["id"])
    ctx.drop_mail(member["id"], trip_id, ["guest_added"])
    ctx.log("guest_removed", actor["id"], member["id"], trip_id)
    places.settle_places(ctx, trip_id, quiet=member["id"])
    if entry["status"] == "going":
        name = "guest_removed"
    elif places.booking(ctx, trip_id, member["id"])["status"] == "going":
        name = "guest_removed_promoted"
    else:
        name = "guest_removed_waiting"
    ctx.mail(name, member["id"], trip, on_behalf=actor["id"] != member["id"])
    if entry["status"] == "going":
        places.alert_contacts(ctx, trip_id, "%s's guest has dropped out." % member["name"])
    places.announce(ctx, trip_id)


def remove_booking(ctx, trip_id, member_id):
    """Takes someone off a trip and drops the mail that no longer applies."""
    ctx.run("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)
    ctx.drop_mail(member_id, trip_id, _BOOKING_MAIL)


def drop_out(ctx, actor, member, trip_id):
    trip = open_trip(ctx, trip_id)
    entry = places.booking(ctx, trip_id, member["id"])
    if not entry:
        raise Refused("You are not signed up for this trip.")
    remove_booking(ctx, trip_id, member["id"])
    ctx.log("dropped_out", actor["id"], member["id"], trip_id)
    ctx.mail("dropped_out", member["id"], trip, on_behalf=actor["id"] != member["id"])
    if entry["status"] == "going":
        places.alert_contacts(ctx, trip_id, "%s has dropped out." % member["name"])
    places.settle_places(ctx, trip_id)
    places.announce(ctx, trip_id)


def accept(ctx, actor, member, trip_id):
    trip = open_trip(ctx, trip_id)
    entry = places.booking(ctx, trip_id, member["id"])
    if not entry:
        raise Refused("You are not on the waiting list for this trip.")
    if entry["status"] == "going":
        return {"status": "going"}
    if ctx.is_late(trip):
        room = places.free(ctx, trip)
        if room < 1:
            raise Refused("Sorry, the place has gone. You are still on the waiting list.")
        with_guest = places.size(entry) <= room
    elif entry["offer_until"]:
        with_guest = False  # an offer is always of one place, for the member
    else:
        raise Refused("Sorry, there is no place on offer to you at the moment.")
    places.give_place(ctx, entry, with_guest)
    ctx.log("accepted", actor["id"], member["id"], trip_id)
    lost_guest = entry["guest"] is not None and not with_guest
    ctx.mail("accepted_without_guest" if lost_guest else "accepted", member["id"], trip,
             guest=entry["guest"] or "", on_behalf=actor["id"] != member["id"])
    places.settle_places(ctx, trip_id)
    places.announce(ctx, trip_id)
    return {"status": "going"}
