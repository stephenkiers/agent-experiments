"""Sign-ups, drop-outs and the waiting list.

A booking is one member, plus any guests. A place is one seat. A booking is
either going or waiting, and the order of waiting bookings is the order they
were made. A waiting booking may carry an offer:

  held  before the late window: one free place is kept for this booking alone
        until the offer expires (only happens when nobody waiting fits).
  open  inside the late window: everyone waiting is offered, first to accept
        gets the place.

`settle` is the one place that decides who moves up or is offered a place.
"""

import json

from . import audit, members, notify
from .clock import HOUR, in_words
from .errors import Refused
from .fields import text

GONE = "Sorry, that place has gone."


def guests(booking):
    return json.loads(booking["guests"])


def seats(booking):
    return 1 + len(guests(booking))


def for_trip(app, trip_id):
    """All bookings, in the order they were made."""
    return app.store.all("SELECT * FROM bookings WHERE trip_id = ? ORDER BY id", trip_id)


def find(app, trip_id, member_id):
    return app.store.one(
        "SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id
    )


def places_taken(app, trip_id):
    return sum(seats(b) for b in for_trip(app, trip_id) if b["going"])


def waiting(app, trip_id):
    return [b for b in for_trip(app, trip_id) if not b["going"]]


def is_late(app, trip, now):
    return now >= trip["starts_at"] - app.config.late_window_hours * HOUR


def state_of(app, trip_id, member_id):
    """Where one member stands: going, waiting, offered or none."""
    booking = find(app, trip_id, member_id)
    if booking is None:
        return {"status": "none"}
    if booking["going"]:
        return {"status": "going"}
    position = [b["id"] for b in waiting(app, trip_id)].index(booking["id"]) + 1
    return {"status": "offered" if booking["offer"] else "waiting", "position": position}


def _signup_reply(app, trip_id, member_id):
    state = state_of(app, trip_id, member_id)
    if state["status"] == "going":
        return state
    return {"status": "waiting", "position": state["position"]}


# ---- moving people up -------------------------------------------------------

def _mail(app, kind, booking, trip, now, **values):
    member = app.store.one("SELECT * FROM members WHERE id = ?", booking["member_id"])
    notify.tell_about_trip(app, kind, member, trip, now, **values)


def _set_offer(app, booking, offer, expires=None):
    app.store.run(
        "UPDATE bookings SET offer = ?, offer_expires = ? WHERE id = ?",
        offer, expires, booking["id"],
    )


def _set_going(app, booking, names):
    app.store.run(
        "UPDATE bookings SET going = 1, offer = NULL, offer_expires = NULL, lapsed = 0,"
        " guests = ? WHERE id = ?",
        json.dumps(names), booking["id"],
    )


def settle(app, trip, now, quiet_member=None):
    """Bring the waiting list up to date with the free places and the clock.

    Safe to call at any time. `quiet_member` is the person making the current
    request: they see the result in the reply, so are not mailed about moving up.
    """
    if trip["cancelled"] or now >= trip["starts_at"]:
        app.store.run(
            "UPDATE bookings SET offer = NULL, offer_expires = NULL WHERE trip_id = ?", trip["id"]
        )
        return

    free = trip["places"] - places_taken(app, trip["id"])
    if free <= 0:
        for booking in waiting(app, trip["id"]):
            if booking["offer"]:
                _set_offer(app, booking, None)
                _mail(app, "place_gone", booking, trip, now)
        app.store.run("UPDATE bookings SET lapsed = 0 WHERE trip_id = ?", trip["id"])
        return

    if is_late(app, trip, now):
        for booking in waiting(app, trip["id"]):
            if booking["offer"] != "open":
                _set_offer(app, booking, "open")
                _mail(app, "offer_open", booking, trip, now)
        return

    for booking in waiting(app, trip["id"]):
        if booking["offer"] == "open":  # the trip was moved further off
            _set_offer(app, booking, None)
        elif booking["offer"] == "held" and booking["offer_expires"] <= now:
            _set_offer(app, booking, None)
            app.store.run("UPDATE bookings SET lapsed = 1 WHERE id = ?", booking["id"])

    queue = waiting(app, trip["id"])
    holder = next((b for b in queue if b["offer"] == "held"), None)
    for booking in queue:
        # One free place is spoken for while somebody else holds an offer.
        reserved = 1 if holder and holder["id"] != booking["id"] else 0
        if seats(booking) <= free - reserved:
            _set_going(app, booking, guests(booking))
            if booking["member_id"] != quiet_member:
                _mail(app, "moved_up", booking, trip, now)
            return settle(app, trip, now, quiet_member)

    if holder is None:
        booking = next((b for b in queue if not b["lapsed"]), None)
        if booking:
            late_from = trip["starts_at"] - app.config.late_window_hours * HOUR
            expires = int(min(now + app.config.claim_hours * HOUR, late_from))
            _set_offer(app, booking, "held", expires)
            _mail(app, "offer_held", booking, trip, now,
                  claim_by=in_words(expires, app.config.zone))


def upcoming_trips(app, now, member_id):
    """Trips the member is booked on that have not started and are not cancelled, soonest first."""
    return app.store.all(
        "SELECT t.* FROM bookings b JOIN trips t ON t.id = b.trip_id"
        " WHERE b.member_id = ? AND t.starts_at > ? AND NOT t.cancelled"
        " ORDER BY t.starts_at, t.id",
        member_id, now,
    )


def release_all(app, now, member_id):
    """Drop a removed member from every trip that has not started."""
    for trip in upcoming_trips(app, now, member_id):
        app.store.run(
            "DELETE FROM bookings WHERE trip_id = ? AND member_id = ?", trip["id"], member_id
        )
        settle(app, trip, now)


# ---- what members and organisers ask for ------------------------------------

def _require_open(trip, now):
    if now >= trip["starts_at"]:
        raise Refused(409, "Sorry, this trip has already started.")
    if trip["cancelled"]:
        raise Refused(409, "Sorry, this trip has been cancelled.")


def _subject_of(app, actor, body):
    """Who a request is about: the caller, or for organisers any member."""
    member_id = body.get("member_id")
    if member_id is None or (type(member_id) is int and member_id == actor["id"]):
        return actor
    if not actor["organiser"]:
        raise Refused(403, "Only an organiser can do this for someone else.")
    return members.get_active(app, member_id)


def _guest_name(app, body):
    value = body.get("guest_name")
    if value is None or value == "":
        return None
    if app.config.guest_limit == 0:
        raise Refused(409, "Sorry, guests cannot come on club trips.")
    return text(value, "Please give the name of your guest as short text.", 100)


def _require_not_closed(app, trip, now):
    hours = app.config.signup_closes_hours
    if hours > 0 and now > trip["starts_at"] - hours * HOUR:
        raise Refused(409, "Sorry, sign-ups for this trip have closed.")


def signup(app, now, actor, trip, body):
    _require_open(trip, now)
    member = _subject_of(app, actor, body)
    guest = _guest_name(app, body)
    booking = find(app, trip["id"], member["id"])
    if booking is None:
        _require_not_closed(app, trip, now)
        _book(app, now, trip, member, [guest] if guest else [])
    elif guest and guest.casefold() not in (g.casefold() for g in guests(booking)):
        _require_not_closed(app, trip, now)
        _add_guest(app, trip, booking, guest)
    else:
        return _signup_reply(app, trip["id"], member["id"])  # asked twice: no change

    settle(app, trip, now, quiet_member=member["id"])
    reply = _signup_reply(app, trip["id"], member["id"])
    if member["id"] != actor["id"]:
        audit.record(app, now, actor, "signed up", member, trip["id"])
        if reply["status"] == "going":
            names = guests(find(app, trip["id"], member["id"]))
            notify.tell_about_trip(app, "signed_up_for_you", member, trip, now,
                                   guests=_with_guests(names))
        else:
            notify.tell_about_trip(app, "waiting_list_for_you", member, trip, now,
                                   position=reply["position"])
    return reply


def _with_guests(names):
    return f", with your guest {' and '.join(names)}" if names else ""


def _book(app, now, trip, member, names):
    """Make a booking: going if it can be, otherwise at the back of the queue."""
    queue = waiting(app, trip["id"])
    free = trip["places"] - places_taken(app, trip["id"])
    limit = trip["reserve_limit"]
    held = any(b["offer"] == "held" for b in queue)
    if limit is not None and len(queue) >= limit and not (1 + len(names) <= free - held):
        raise Refused(409, "Sorry, this trip is full and its waiting list is full too.")
    going = (
        1 + len(names) <= free
        and not any(b["offer"] for b in queue)
        and not (queue and is_late(app, trip, now))
    )
    app.store.run(
        "INSERT INTO bookings (trip_id, member_id, guests, going) VALUES (?, ?, ?, ?)",
        trip["id"], member["id"], json.dumps(names), int(going),
    )


def _add_guest(app, trip, booking, guest):
    names = guests(booking)
    if len(names) >= app.config.guest_limit:
        raise Refused(409, "Sorry, you cannot bring another guest on this trip.")
    free = trip["places"] - places_taken(app, trip["id"])
    offered = any(b["offer"] for b in waiting(app, trip["id"]))
    if not booking["going"] or free < 1 or offered:
        raise Refused(409, "Sorry, there is no free place for a guest on this trip.")
    app.store.run(
        "UPDATE bookings SET guests = ? WHERE id = ?", json.dumps(names + [guest]), booking["id"]
    )


def dropout(app, now, actor, trip, body):
    if now >= trip["starts_at"]:
        raise Refused(409, "Sorry, this trip has already started, so it is too late to drop out.")
    member = _subject_of(app, actor, body)
    booking = find(app, trip["id"], member["id"])
    if booking and not trip["cancelled"]:  # a cancelled trip keeps its list
        app.store.run("DELETE FROM bookings WHERE id = ?", booking["id"])
        if member["id"] != actor["id"]:
            audit.record(app, now, actor, "dropped out", member, trip["id"])
            notify.tell_about_trip(app, "dropped_out_for_you", member, trip, now)
        settle(app, trip, now)
    return state_of(app, trip["id"], member["id"])


def accept(app, now, actor, trip, body):
    """Take an offered place, leaving guests behind if there is no room."""
    member = _subject_of(app, actor, body)
    booking = find(app, trip["id"], member["id"])
    if booking and booking["going"] and not trip["cancelled"]:
        return {"status": "going"}
    _require_open(trip, now)
    free = trip["places"] - places_taken(app, trip["id"])
    if booking is None or not booking["offer"] or free < 1:
        raise Refused(409, GONE)
    _set_going(app, booking, guests(booking)[: free - 1])
    if member["id"] != actor["id"]:
        audit.record(app, now, actor, "accepted a place", member, trip["id"])
        notify.tell_about_trip(app, "signed_up_for_you", member, trip, now,
                               guests=_with_guests(guests(find(app, trip["id"], member["id"]))))
    settle(app, trip, now)
    return {"status": "going"}
