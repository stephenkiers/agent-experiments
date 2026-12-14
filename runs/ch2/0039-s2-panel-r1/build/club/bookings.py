"""Places and waiting lists: who is going, and what happens when a place frees up.

A booking is a member plus any guests. The whole party is either going or
waiting; a guest never waits alone.
"""
import json

from . import clock, members, notices, mail, validate
from .errors import Refused


def size(booking):
    return 1 + len(json.loads(booking["guests"]))


def for_trip(ctx, trip_id, status):
    """Bookings with their member's details, in the order people joined."""
    return ctx.all(
        "SELECT bookings.*, members.name, members.phone, members.email, members.hidden"
        " FROM bookings JOIN members ON members.id = member_id"
        " WHERE trip_id = ? AND status = ? ORDER BY bookings.id", trip_id, status)


def find(ctx, trip_id, member_id):
    return ctx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                   trip_id, member_id)


def places_taken(ctx, trip_id):
    return sum(size(b) for b in ctx.all(
        "SELECT guests FROM bookings WHERE trip_id = ? AND status = 'going'", trip_id))


def free_places(ctx, trip):
    """Negative when the trip is over-full."""
    return trip["places"] - places_taken(ctx, trip["id"])


def position(ctx, booking):
    return ctx.one(
        "SELECT count(*) AS n FROM bookings WHERE trip_id = ? AND status = 'waiting' AND id <= ?",
        booking["trip_id"], booking["id"])["n"]


def status_of(ctx, trip_id, member_id):
    booking = find(ctx, trip_id, member_id)
    if booking["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position(ctx, booking)}


def _started(ctx, trip):
    return clock.parse(trip["starts_at"]) <= ctx.time


def _open_trip(ctx, trip_id):
    trip = ctx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if not trip:
        raise Refused(404, "no such trip")
    if trip["cancelled"]:
        raise Refused(409, "this trip has been cancelled")
    if _started(ctx, trip):
        raise Refused(409, "this trip has already started")
    return trip


def _subject_member(ctx, actor, body):
    """The member being acted for: the caller, unless an organiser names another."""
    member_id = body.get("member_id")
    if member_id is None or member_id == actor["id"]:
        return members.get(ctx, actor["id"])
    if not actor["organiser"]:
        raise Refused(403, "only an organiser can do this for someone else")
    return members.get(ctx, validate.whole_number(member_id, "member_id", high=2**62))


def _offer(ctx, trip, member):
    notices.send(ctx, "place_offered", member, trip, expires=True)


def settle(ctx, trip_id, free_before):
    """Deal with free places after something has changed.

    Normally the first people waiting who fit are moved up. Close to the trip
    nobody is moved: if a place has just become free, those who could take it
    are emailed and the first to accept gets it.
    """
    trip = ctx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip["cancelled"] or _started(ctx, trip):
        return
    free = free_places(ctx, trip)
    waiting = for_trip(ctx, trip_id, "waiting")
    if ctx.settings.is_late(clock.parse(trip["starts_at"]), ctx.time):
        if free > max(free_before, 0):
            for booking in waiting:
                if size(booking) <= free:
                    _offer(ctx, trip, person(booking))
        return
    for booking in waiting:
        # Someone who does not fit is passed over but keeps their turn.
        if size(booking) <= free:
            free -= size(booking)
            ctx.run("UPDATE bookings SET status = 'going' WHERE id = ?", booking["id"])
            ctx.log(None, "promoted", trip_id, booking["member_id"])
            mail.withdraw(ctx, booking["member_id"], trip_id, ("signed_up", "place_offered"))
            notices.send(ctx, "promoted", person(booking), trip, expires=True,
                         party=_party(booking))


def person(booking):
    """The member on a booking, in the form mail is addressed to."""
    return {"id": booking["member_id"], "name": booking["name"], "email": booking["email"]}


def _party(booking):
    guests = json.loads(booking["guests"])
    return f"you and {', '.join(guests)}" if guests else "you"


def _tell_member(ctx, trip, member):
    booking = find(ctx, trip["id"], member["id"])
    if booking["status"] == "going":
        standing = "You have a place."
    else:
        standing = (f"The trip is full, so you are number {position(ctx, booking)}"
                    " on the waiting list.")
    mail.withdraw(ctx, member["id"], trip["id"], ("signed_up", "dropped"))
    notices.send(ctx, "signed_up", member, trip, expires=True,
                 standing=standing, party=_party(booking))


def sign_up(ctx, actor, trip_id, body):
    trip = _open_trip(ctx, trip_id)
    member = _subject_member(ctx, actor, body)
    guest = validate.text(body, "guest_name", required=False, limit=100)
    over_limit = validate.flag(body, "over_limit")
    if over_limit and not actor["organiser"]:
        raise Refused(403, "only an organiser can go over the limit")
    booking = find(ctx, trip_id, member["id"])
    free = free_places(ctx, trip)
    most = ctx.settings["guests_per_member"]

    if booking:
        guests = json.loads(booking["guests"])
        changed = []
        if guest and guest not in guests:
            if len(guests) >= most:
                raise Refused(409, f"each member may bring {most} guest(s) per trip;"
                                   " your booking has not changed")
            if not over_limit and (booking["status"] == "waiting" or free < 1):
                raise Refused(409, "there is no room to add a guest; your booking has not changed")
            guests.append(guest)
            ctx.run("UPDATE bookings SET guests = ? WHERE id = ?", json.dumps(guests),
                    booking["id"])
            changed.append(f"guest added: {guest}")
        if over_limit and booking["status"] == "waiting":
            ctx.run("UPDATE bookings SET status = 'going' WHERE id = ?", booking["id"])
            changed.append("given a place over the limit")
        if not changed:
            return status_of(ctx, trip_id, member["id"])  # e.g. a double click
        action, detail = "booking_changed", "; ".join(changed)
    else:
        if guest and most < 1:
            raise Refused(409, "guests cannot be brought on trips")
        party = 2 if guest else 1
        # Close to the trip, a free place belongs to the people already waiting.
        queue_first = any(size(b) <= free for b in for_trip(ctx, trip_id, "waiting"))
        going = over_limit or (party <= free and not queue_first)
        ctx.run("INSERT INTO bookings (trip_id, member_id, status, guests) VALUES (?, ?, ?, ?)",
                trip_id, member["id"], "going" if going else "waiting",
                json.dumps([guest] if guest else []))
        action = "signed_up" if going else "joined_waiting_list"
        detail = f"with guest {guest}" if guest else ""
        if over_limit:
            detail = f"{detail} (over the limit allowed)".strip()
        if not going and party <= free:
            _offer(ctx, trip, member)

    ctx.log(actor, action, trip_id, member["id"], detail)
    if member["id"] != actor["id"]:
        _tell_member(ctx, trip, member)
    return status_of(ctx, trip_id, member["id"])


def accept(ctx, actor, trip_id, body):
    """Take a place offered to the waiting list close to the trip."""
    trip = _open_trip(ctx, trip_id)
    member = _subject_member(ctx, actor, body)
    booking = find(ctx, trip_id, member["id"])
    if not booking:
        raise Refused(409, "you are not on the waiting list for this trip")
    if booking["status"] == "waiting":
        if size(booking) > free_places(ctx, trip):
            raise Refused(409, "sorry, there is no place free for you at the moment;"
                               " you are still on the waiting list")
        ctx.run("UPDATE bookings SET status = 'going' WHERE id = ?", booking["id"])
        ctx.log(actor, "accepted_place", trip_id, member["id"])
        mail.withdraw(ctx, member["id"], trip_id, ("place_offered",))
        if member["id"] != actor["id"]:
            _tell_member(ctx, trip, member)
    return {"status": "going"}


def drop_out(ctx, actor, trip_id, body):
    """Leave a trip, or with guest_only/guest_name remove just the guest."""
    trip = _open_trip(ctx, trip_id)
    member = _subject_member(ctx, actor, body)
    booking = find(ctx, trip_id, member["id"])
    if not booking:
        raise Refused(409, "not signed up for this trip")
    free_before = free_places(ctx, trip)
    guest = validate.text(body, "guest_name", required=False, limit=100)
    if validate.flag(body, "guest_only") or guest:
        guests = json.loads(booking["guests"])
        if not guests or (guest and guest not in guests):
            raise Refused(409, "there is no such guest on this booking")
        removed = guest or guests[-1]
        guests.remove(removed)
        ctx.run("UPDATE bookings SET guests = ? WHERE id = ?", json.dumps(guests), booking["id"])
        ctx.log(actor, "guest_removed", trip_id, member["id"], removed)
        what = f"your guest {removed}"
    else:
        _delete(ctx, trip_id, member["id"])
        ctx.log(actor, "dropped_out", trip_id, member["id"],
                "had a place" if booking["status"] == "going" else "was waiting")
        what = "you"

    if member["id"] != actor["id"]:
        mail.withdraw(ctx, member["id"], trip_id, ("signed_up",))
        notices.send(ctx, "dropped", member, trip, what=what)
    settle(ctx, trip_id, free_before)
    if booking["status"] == "going":
        _warn_if_late(ctx, actor, trip_id, member)


def _warn_if_late(ctx, actor, trip_id, member):
    trip = ctx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if not ctx.settings.is_late(clock.parse(trip["starts_at"]), ctx.time):
        return
    free = free_places(ctx, trip)
    waiting = ", ".join(b["name"] for b in for_trip(ctx, trip_id, "waiting")) or "nobody"
    notices.tell_contacts(
        ctx, actor, trip,
        f"{member['name']} has given up a place close to the trip. Places free now:"
        f" {max(free, 0)}. Waiting: {waiting}.")


def _delete(ctx, trip_id, member_id):
    ctx.run("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)
    forget_unsent_reminder(ctx, trip_id, member_id)
    mail.withdraw(ctx, member_id, trip_id, ("promoted", "place_offered", "reminder"))


def forget_unsent_reminder(ctx, trip_id, member_id):
    """A reminder still in the queue was never received, so they may need it again."""
    if ctx.one("SELECT 1 FROM mail WHERE trip_id = ? AND member_id = ? AND kind = 'reminder'"
               " AND status = 'pending'", trip_id, member_id):
        ctx.run("DELETE FROM reminders WHERE trip_id = ? AND member_id = ?", trip_id, member_id)


def release_all(ctx, actor, member_id):
    """Free a removed member's places on trips that have not started."""
    rows = ctx.all(
        "SELECT trips.* FROM trips JOIN bookings ON trip_id = trips.id"
        " WHERE member_id = ? AND cancelled = 0 AND starts_at > ?", member_id, ctx.now)
    member = members.get(ctx, member_id, active=False)
    for trip in rows:
        had_place = find(ctx, trip["id"], member_id)["status"] == "going"
        free_before = free_places(ctx, trip)
        _delete(ctx, trip["id"], member_id)
        ctx.log(actor, "dropped_out", trip["id"], member_id, "removed from the club")
        settle(ctx, trip["id"], free_before)
        if had_place:
            _warn_if_late(ctx, actor, trip["id"], member)
