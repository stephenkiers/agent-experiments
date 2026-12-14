"""Sign-ups, drop-outs and the waiting list.

Rules:
- A booking is a member plus any guests. It is wholly going or wholly waiting.
- The waiting list is first come, first served. A booking too big for the free
  places is passed over but keeps its position.
- Until the late window (late_window_hours before the start) freed places are
  handed out automatically. Inside it, everyone waiting is emailed and the first
  to accept gets the place.
- The service never takes a place away, even if a trip is left over-full.
"""
import json

from . import fields, mail
from .errors import Refused


def guests(booking):
    return json.loads(booking["guests"])


def size(booking):
    return 1 + len(guests(booking))


def places_taken(ctx, trip_id):
    return sum(size(b) for b in ctx.all(
        "SELECT * FROM bookings WHERE trip_id = ? AND status = 'going'", trip_id))


def free_places(ctx, trip):
    """Negative when the trip is over-full."""
    return trip["places"] - places_taken(ctx, trip["id"])


def waiting_list(ctx, trip_id):
    return ctx.all(
        "SELECT * FROM bookings WHERE trip_id = ? AND status = 'waiting' ORDER BY id", trip_id)


def find(ctx, trip_id, member_id):
    return ctx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                   trip_id, member_id)


def is_late(ctx, trip):
    return ctx.now >= trip["starts_at"] - ctx.settings["late_window_hours"] * 3600


def require_open(ctx, trip):
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled.")
    if ctx.now >= trip["starts_at"]:
        raise Refused(409, "This trip has already started.")


def status_of(ctx, booking):
    if booking["status"] == "going":
        return {"status": "going"}
    position = ctx.one(
        "SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting' AND id <= ?",
        booking["trip_id"], booking["id"])[0]
    return {"status": "waiting", "position": position}


def _spare_places(ctx, trip):
    """Free places that nobody on the waiting list could use."""
    spare = free_places(ctx, trip)
    for booking in waiting_list(ctx, trip["id"]):
        if size(booking) <= spare:
            spare -= size(booking)
    return spare


def _member(ctx, member_id):
    return ctx.one("SELECT * FROM members WHERE id = ?", member_id)


def _guest_line(names):
    return f"Also booked with you: {', '.join(names)}." if names else ""


def _tell_member(ctx, kind, trip, booking):
    member = _member(ctx, booking["member_id"])
    mail.queue(ctx, kind, member["email"], member["id"], trip, name=member["name"],
               guests=_guest_line(guests(booking)),
               position=status_of(ctx, booking).get("position", ""),
               free=max(free_places(ctx, trip), 0))


def tell_contacts(ctx, kind, trip, about_id=None):
    """Organisers hear about late changes so they can phone people."""
    about = _member(ctx, about_id) if about_id else None
    recipients = [(m["email"], m["id"]) for m in mail.trip_contacts(ctx, trip["id"])]
    for address, member_id in recipients or [(mail.club_contact(ctx), None)]:
        mail.queue(ctx, kind, address, member_id, trip, about_member_id=about_id,
                   person=about["name"] if about else "",
                   free=max(free_places(ctx, trip), 0),
                   waiting=len(waiting_list(ctx, trip["id"])))


def _set_status(ctx, booking, status):
    ctx.run("UPDATE bookings SET status = ? WHERE id = ?", status, booking["id"])


def fill(ctx, trip, freed):
    """Deal with free places. `freed` says whether more have just become free."""
    if trip["cancelled"] or ctx.now >= trip["starts_at"]:
        return
    if is_late(ctx, trip):
        if freed and free_places(ctx, trip) > 0:
            for booking in waiting_list(ctx, trip["id"]):
                _tell_member(ctx, "place_free", trip, booking)
        return
    free = free_places(ctx, trip)
    for booking in waiting_list(ctx, trip["id"]):
        if size(booking) <= free:
            free -= size(booking)
            _set_status(ctx, booking, "going")
            ctx.record(None, "promoted", trip["id"], booking["member_id"])
            _tell_member(ctx, "promoted", trip, find(ctx, trip["id"], booking["member_id"]))


def _offer_if_fits(ctx, trip, booking):
    """In the late window, tell someone who has just become able to accept."""
    if (booking["status"] == "waiting" and is_late(ctx, trip)
            and size(booking) <= free_places(ctx, trip)):
        _tell_member(ctx, "place_free", trip, booking)


def _subject_of(ctx, actor, body):
    """Who is being booked. Organisers may act for someone else by giving member_id."""
    if body.get("member_id") is None:
        return actor
    member_id = fields.whole_number(body, "member_id", high=10 ** 15)
    if member_id == actor["id"]:
        return actor
    if not actor["organiser"]:
        raise Refused(403, "Only an organiser can do that for someone else.")
    member = _member(ctx, member_id)
    if member is None or not member["active"]:
        raise Refused(404, "There is no such member.")
    return member


def _kind(base, actor, member):
    return base if actor["id"] == member["id"] else base + "_by_organiser"


def sign_up(ctx, actor, trip, body):
    require_open(ctx, trip)
    member = _subject_of(ctx, actor, body)
    over_limit = fields.flag(body, "over_limit")
    if over_limit and not actor["organiser"]:
        raise Refused(403, "Only an organiser can go over the limit.")
    guest = None
    if body.get("guest_name") is not None:
        guest = fields.text(body, "guest_name", max_length=100) or None
    booking = find(ctx, trip["id"], member["id"])
    if booking is None:
        return _new_booking(ctx, actor, member, trip, guest, over_limit)
    return _change_booking(ctx, actor, member, trip, booking, guest, over_limit)


def _new_booking(ctx, actor, member, trip, guest, over_limit):
    names = [guest] if guest else []
    if len(names) > ctx.settings["guests_per_trip"]:
        raise Refused(409, "Guests can't be booked on trips at the moment.")
    fits = 1 + len(names) <= _spare_places(ctx, trip)
    status = "going" if fits or over_limit else "waiting"
    ctx.run("INSERT INTO bookings (trip_id, member_id, status, guests) VALUES (?, ?, ?, ?)",
            trip["id"], member["id"], status, json.dumps(names))
    booking = find(ctx, trip["id"], member["id"])
    ctx.record(actor, "signed_up" if status == "going" else "joined_waiting_list",
               trip["id"], member["id"], guests=len(names),
               over_limit=over_limit and not fits)
    _tell_member(ctx, _kind("signed_up" if status == "going" else "waitlisted", actor, member),
                 trip, booking)
    _offer_if_fits(ctx, trip, booking)
    return status_of(ctx, booking)


def _change_booking(ctx, actor, member, trip, booking, guest, over_limit):
    """A second sign-up: adds a guest, or lets an organiser give a waiting member a place."""
    names = guests(booking)
    adding = guest is not None and guest not in names
    if adding:
        limit = ctx.settings["guests_per_trip"]
        if len(names) >= limit:
            raise Refused(409, f"Only {limit} guest(s) per trip. Remove one first.")
        if booking["status"] == "going" and not over_limit and _spare_places(ctx, trip) < 1:
            raise Refused(409, "There is no room for a guest. Your own booking has not changed.")
        names.append(guest)
        ctx.run("UPDATE bookings SET guests = ? WHERE id = ?", json.dumps(names), booking["id"])
    promoting = over_limit and booking["status"] == "waiting"
    if promoting:
        _set_status(ctx, booking, "going")
    booking = find(ctx, trip["id"], member["id"])
    if adding or promoting:
        ctx.record(actor, "guest_added" if adding else "given_place", trip["id"], member["id"],
                   guests=len(names), over_limit=over_limit)
        base = "signed_up" if promoting else "guest_added"
        _tell_member(ctx, _kind(base, actor, member), trip, booking)
    return status_of(ctx, booking)


def drop_out(ctx, actor, trip, body):
    require_open(ctx, trip)
    member = _subject_of(ctx, actor, body)
    booking = find(ctx, trip["id"], member["id"])
    if booking is None:
        raise Refused(409, "Not signed up for this trip.")
    if fields.flag(body, "guest_only"):
        _remove_guest(ctx, actor, member, trip, booking, body)
        return
    _tell_member(ctx, _kind("dropped_out", actor, member), trip, booking)
    ctx.record(actor, "dropped_out", trip["id"], member["id"], was=booking["status"])
    release(ctx, trip, booking)


def release(ctx, trip, booking):
    """Delete a booking and pass its places on."""
    before = free_places(ctx, trip)
    ctx.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    if is_late(ctx, trip) and not trip["cancelled"]:
        tell_contacts(ctx, "contact_dropout", trip, booking["member_id"])
    after = free_places(ctx, trip)
    fill(ctx, trip, freed=after > before)


def _remove_guest(ctx, actor, member, trip, booking, body):
    names = guests(booking)
    wanted = None
    if body.get("guest_name") is not None:
        wanted = fields.text(body, "guest_name", max_length=100)
    keep = [] if wanted is None else [n for n in names if n != wanted]
    if keep == names:
        raise Refused(409, "There is no such guest on this booking.")
    before = free_places(ctx, trip)
    ctx.run("UPDATE bookings SET guests = ? WHERE id = ?", json.dumps(keep), booking["id"])
    booking = find(ctx, trip["id"], member["id"])
    ctx.record(actor, "guest_removed", trip["id"], member["id"], guests=len(keep))
    _tell_member(ctx, _kind("guest_removed", actor, member), trip, booking)
    freed = free_places(ctx, trip) > max(before, 0)
    if freed and is_late(ctx, trip):
        tell_contacts(ctx, "contact_place_free", trip, member["id"])
    fill(ctx, trip, freed)
    _offer_if_fits(ctx, trip, find(ctx, trip["id"], member["id"]))


def accept(ctx, actor, trip, body):
    """Take a free place from the waiting list: first to accept gets it."""
    require_open(ctx, trip)
    member = _subject_of(ctx, actor, body)
    booking = find(ctx, trip["id"], member["id"])
    if booking is None:
        raise Refused(409, "Not on the waiting list for this trip.")
    if booking["status"] == "going":
        return status_of(ctx, booking)
    if size(booking) > free_places(ctx, trip):
        raise Refused(409, "Sorry, there is no longer room for this booking. "
                           "You are still on the waiting list.")
    _set_status(ctx, booking, "going")
    booking = find(ctx, trip["id"], member["id"])
    ctx.record(actor, "accepted_place", trip["id"], member["id"])
    _tell_member(ctx, _kind("signed_up", actor, member), trip, booking)
    if is_late(ctx, trip):
        tell_contacts(ctx, "contact_accepted", trip, member["id"])
    return status_of(ctx, booking)
