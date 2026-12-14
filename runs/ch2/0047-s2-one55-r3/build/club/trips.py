"""The rules for trips, places and the waiting list.

A booking is one member, possibly with one named guest, who are either "going" or "waiting"
together. A trip keeps its bookings in the order they were made, which is the waiting list order.

A freed place goes straight to the waiting list, except in the last `late_window_hours` before the
start, when everyone waiting is told and the first to accept gets it.
"""

from datetime import timedelta

from . import mail, members
from .clock import format_utc, parse_time
from .errors import Refused
from .validate import boolean, clean_text, whole_number


# ---- facts about a trip ----

def size(booking):
    return 2 if booking["guest_name"] else 1


def places_taken(trip):
    return sum(size(b) for b in trip["bookings"] if b["status"] == "going")


def free_places(trip):
    """Negative when organisers have cut the places below the number already going."""
    return trip["places"] - places_taken(trip)


def waiting_list(trip):
    return [b for b in trip["bookings"] if b["status"] == "waiting"]


def has_started(tx, trip):
    return tx.now >= parse_time(trip["starts_at"])


def in_late_window(tx, trip):
    window = timedelta(hours=tx.config.late_window_hours)
    return not has_started(tx, trip) and tx.now >= parse_time(trip["starts_at"]) - window


def is_open(tx, trip):
    """Whether bookings can still change."""
    return not trip["cancelled"] and not has_started(tx, trip)


def is_offered(tx, trip, booking):
    return (booking["status"] == "waiting" and is_open(tx, trip) and in_late_window(tx, trip)
            and size(booking) <= free_places(trip))


def find_booking(trip, member_id):
    return next((b for b in trip["bookings"] if b["member_id"] == member_id), None)


def position_of(trip, booking):
    return waiting_list(trip).index(booking) + 1


def get_trip(tx, trip_id):
    trip = tx.state["trips"].get(str(trip_id))
    if not trip:
        raise Refused(404, "There is no such trip.")
    return trip


def _open_trip(tx, trip_id):
    trip = get_trip(tx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled.")
    if has_started(tx, trip):
        raise Refused(409, "This trip has already started, so its list can no longer change.")
    return trip


def _record(tx, trip, member_id, action, actor=None):
    trip["history"].append({"at": format_utc(tx.now), "member_id": member_id, "action": action,
                            "by": actor["id"] if actor else None})


# ---- passing places on ----

def settle(tx, trip, free_before):
    """Deal with the waiting list after a change. `free_before` is free_places() beforehand."""
    if not is_open(tx, trip):
        return
    free = free_places(trip)
    if in_late_window(tx, trip):
        if free > max(free_before, 0):
            for booking in waiting_list(trip):
                mail.offer(tx, trip, booking, free)
        return
    for booking in waiting_list(trip):
        # A pair that does not fit is passed over but keeps its place at the front.
        if size(booking) <= free_places(trip):
            booking["status"] = "going"
            _record(tx, trip, booking["member_id"], "moved in from waiting list")
            mail.promoted(tx, trip, booking)


def settle_all(tx):
    for trip in tx.state["trips"].values():
        settle(tx, trip, free_places(trip))


def _after_place_freed(tx, trip, member_id, free_before):
    if free_places(trip) > free_before and in_late_window(tx, trip):
        mail.place_freed_late(tx, trip, tx.state["members"][str(member_id)], free_places(trip))
    settle(tx, trip, free_before)


# ---- what members (or organisers for them) do ----

def sign_up(tx, trip_id, member, actor, body):
    trip = _open_trip(tx, trip_id)
    guest = body.get("guest_name")
    if guest is not None:
        guest = clean_text(guest, "guest_name", 100)
    on_behalf = actor["id"] != member["id"]
    booking = find_booking(trip, member["id"])

    if booking is None:
        booking = {"member_id": member["id"], "guest_name": guest, "status": "waiting"}
        # A newcomer gets a place if one fits. In the late window they may not take one that
        # somebody already waiting could accept; outside it, nobody waiting can be in that position.
        free = free_places(trip)
        offered_to_others = (in_late_window(tx, trip)
                             and any(size(b) <= free for b in waiting_list(trip)))
        if size(booking) <= free and not offered_to_others:
            booking["status"] = "going"
        trip["bookings"].append(booking)
        _record(tx, trip, member["id"], f"signed up ({booking['status']})", actor)
        if booking["status"] == "going":
            mail.signed_up(tx, trip, booking, on_behalf)
        else:
            mail.joined_waiting_list(tx, trip, booking, position_of(trip, booking),
                                     is_offered(tx, trip, booking), on_behalf)
    elif guest and guest != booking["guest_name"]:
        if not booking["guest_name"]:
            free = free_places(trip)
            if free < 1:
                raise Refused(409, "The trip is full, so a guest cannot be added. "
                                   "Your own booking has not changed.")
            # In the late window the free place may already be on offer to the waiting list.
            if booking["status"] == "going" and any(size(b) <= free for b in waiting_list(trip)):
                raise Refused(409, "The free place is on offer to the waiting list, so a guest "
                                   "cannot be added. Your own booking has not changed.")
        booking["guest_name"] = guest
        _record(tx, trip, member["id"], "added or renamed guest", actor)
        mail.guest_added(tx, trip, booking, on_behalf)

    return booking_status(trip, booking)


def booking_status(trip, booking):
    if booking["status"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position_of(trip, booking)}


def drop_out(tx, trip_id, member, actor, body):
    trip = _open_trip(tx, trip_id)
    booking = find_booking(trip, member["id"])
    if booking is None:
        raise Refused(409, "Not signed up for this trip.")
    on_behalf = actor["id"] != member["id"]
    free_before = free_places(trip)

    if boolean(body.get("guest_only", False), "guest_only"):
        guest = booking["guest_name"]
        if not guest:
            raise Refused(409, "There is no guest on this booking.")
        booking["guest_name"] = None
        _record(tx, trip, member["id"], "removed guest", actor)
        mail.guest_removed(tx, trip, booking, guest, on_behalf)
    else:
        trip["bookings"].remove(booking)
        _record(tx, trip, member["id"], "dropped out", actor)
        mail.dropped_out(tx, trip, booking, on_behalf)
    _after_place_freed(tx, trip, member["id"], free_before)


def accept(tx, trip_id, member, actor):
    trip = _open_trip(tx, trip_id)
    booking = find_booking(trip, member["id"])
    if booking is None:
        raise Refused(409, "Not on the waiting list for this trip.")
    if booking["status"] != "going":
        if not is_offered(tx, trip, booking):
            if booking["guest_name"] and free_places(trip) == 1:
                raise Refused(409, "You and your guest need two places and only one is free.")
            raise Refused(409, "There is no place on offer at the moment.")
        booking["status"] = "going"
        _record(tx, trip, member["id"], "accepted a place", actor)
        mail.accepted(tx, trip, booking, actor["id"] != member["id"])
    return {"status": "going"}


def release_member(tx, member_id):
    """Take a removed member off every trip that has not started, passing on their places."""
    for trip in tx.state["trips"].values():
        if not is_open(tx, trip):
            continue
        if member_id in trip["contacts"]:
            trip["contacts"].remove(member_id)
        booking = find_booking(trip, member_id)
        if booking:
            free_before = free_places(trip)
            trip["bookings"].remove(booking)
            _record(tx, trip, member_id, "removed from the club")
            _after_place_freed(tx, trip, member_id, free_before)


# ---- what organisers do to trips ----

def _starts_at(tx, value):
    try:
        return format_utc(parse_time(value, assume=tx.config.timezone))
    except (ValueError, TypeError, AttributeError, OverflowError):
        raise Refused(400, "starts_at must be a time such as 2027-05-01T08:00:00Z.") from None


def _fields(tx, body):
    """Check and tidy whichever trip fields are present."""
    fields = {}
    if "title" in body:
        fields["title"] = clean_text(body["title"], "title", 200)
    if "starts_at" in body:
        fields["starts_at"] = _starts_at(tx, body["starts_at"])
    if "places" in body:
        fields["places"] = whole_number(body["places"], "places", 1, 10000)
    if "details" in body:
        fields["details"] = clean_text(body["details"], "details", 2000,
                                       required=False, multiline=True)
    if "contacts" in body:
        if not isinstance(body["contacts"], list):
            raise Refused(400, "contacts must be a list of member ids.")
        ids = [members.get_active(tx, i)["id"] for i in body["contacts"]]
        fields["contacts"] = list(dict.fromkeys(ids))
    return fields


def create(tx, actor, body):
    for key in ("title", "starts_at", "places"):
        if key not in body:
            raise Refused(400, f"{key} is required.")
    trip = {"id": tx.new_id(), "details": "", "contacts": [actor["id"]], "cancelled": False,
            "bookings": [], "reminded": [], "history": [], **_fields(tx, body)}
    tx.state["trips"][str(trip["id"])] = trip
    return trip["id"]


def update(tx, trip_id, body):
    trip = get_trip(tx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "This trip has been cancelled.")
    fields = _fields(tx, body)
    new = {k: v for k, v in fields.items() if v != trip[k]}
    if has_started(tx, trip) and ("starts_at" in new or "places" in new):
        raise Refused(409, "This trip has started; its time and places can no longer change.")
    if "starts_at" in new and parse_time(new["starts_at"]) <= tx.now:
        raise Refused(400, "The new start time is in the past.")

    free_before = free_places(trip)
    changes = []
    if "title" in new:
        changes.append(f"Title: was '{trip['title']}', now '{new['title']}'")
    if "starts_at" in new:
        changes.append(f"Date and time: was {mail.when(tx, trip)}, now {mail.when(tx, new)}")
        trip["reminded"] = []  # remind again for the new date
    if "details" in new:
        changes.append("Details: updated (see below)")
    trip.update(new)

    if changes and not has_started(tx, trip):
        for booking in trip["bookings"]:
            mail.changed(tx, trip, booking, changes)
    settle(tx, trip, free_before)


def cancel(tx, trip_id):
    trip = _open_trip(tx, trip_id)
    trip["cancelled"] = True
    for booking in trip["bookings"]:
        mail.cancelled(tx, trip, booking)
