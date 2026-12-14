"""Who gets a place, and when. All the rules about places are in this file.

A booking is one member and any guests; a place is one seat. Call `settle` after
anything that changes a trip, and regularly as time passes. It is safe to call
at any time and does nothing when there is nothing to do.

Before the late window (the last `late_window_hours` before the start):
  * free places go at once to the first waiting booking that fits;
  * if a booking is too big for what is free and nothing smaller is waiting, the
    free places are held for it for `claim_hours` ("held" offer), one booking at
    a time, in waiting order.
Inside the late window nothing moves by itself: everyone waiting is offered the
place and the first to accept gets it ("open" offer).
A trip with more people than places (an organiser cut them) moves nobody.
"""

import json


def size(booking):
    return 1 + len(json.loads(booking["guests"]))


def bookings(db, trip_id, status):
    """Bookings of members, in the order they arrived."""
    return db.all("SELECT * FROM bookings WHERE trip_id = ? AND status = ? ORDER BY id",
                  trip_id, status)


def places_taken(db, trip_id):
    return sum(size(b) for b in bookings(db, trip_id, "going"))


def free_places(db, trip):
    """Negative when the trip is over-full."""
    return trip["places"] - places_taken(db, trip["id"])


def is_open(trip, now):
    """Can bookings still change?"""
    return not trip["cancelled"] and now < trip["starts_at"]


def is_late(service, trip, now):
    return now >= trip["starts_at"] - service.config.late_window_hours * 3600


def has_offer(db, trip, booking, now):
    return (booking["status"] == "waiting" and booking["offer"] is not None
            and is_open(trip, now) and free_places(db, trip) > 0)


def places_freed(db, trip_id):
    """A place came free, so those who let an earlier offer run out get another turn."""
    db.run("UPDATE bookings SET lapsed = 0 WHERE trip_id = ?", trip_id)


def give_place(db, booking, guests=None):
    """Turn a waiting booking into a going one, keeping `guests` (default: all)."""
    kept = json.loads(booking["guests"]) if guests is None else guests
    db.run("UPDATE bookings SET status = 'going', guests = ?, offer = NULL, "
           "offer_expires = NULL, told = 0, lapsed = 0 WHERE id = ?",
           json.dumps(kept), booking["id"])


def member_of(db, booking):
    return db.one("SELECT * FROM members WHERE id = ?", booking["member_id"])


def settle(service, trip, now, acting=None):
    """Bring a trip's bookings up to date.

    `acting` is the id of a booking made by the current request; its owner hears the
    result from that request, so gets no separate "you have a place" mail.
    """
    if not is_open(trip, now):
        return
    if free_places(service.db, trip) > 0:
        if is_late(service, trip, now):
            _offer_to_everyone(service, trip, now)
        else:
            _fill_places(service, trip, now, acting)
    if free_places(service.db, trip) <= 0:
        _withdraw_offers(service, trip, now)


def _offer_to_everyone(service, trip, now):
    free = free_places(service.db, trip)
    for booking in bookings(service.db, trip["id"], "waiting"):
        if booking["offer"] != "open":
            service.db.run("UPDATE bookings SET offer = 'open', offer_expires = NULL, "
                           "told = 1 WHERE id = ?", booking["id"])
            service.queue_mail("offer_open", member_of(service.db, booking), now, trip,
                               free=str(free))


def _fill_places(service, trip, now, acting):
    db = service.db
    # The trip may have been moved later, out of the late window.
    db.run("UPDATE bookings SET offer = NULL WHERE trip_id = ? AND offer = 'open'", trip["id"])
    db.run("UPDATE bookings SET offer = NULL, offer_expires = NULL, lapsed = 1 "
           "WHERE trip_id = ? AND offer = 'held' AND offer_expires <= ?", trip["id"], now)

    while (free := free_places(db, trip)) > 0:
        waiting = bookings(db, trip["id"], "waiting")
        holder = next((b for b in waiting if b["offer"] == "held"), None)
        # Places held for an offer can only be used by the booking holding them.
        held = min(free, size(holder) - 1) if holder else 0
        first_fit = next(
            (b for b in waiting
             if size(b) <= free - held + (held if holder and b["id"] == holder["id"] else 0)),
            None)
        if first_fit is None:
            break
        give_place(db, first_fit)
        if first_fit["id"] != acting:
            service.queue_mail("promoted", member_of(db, first_fit), now, trip)

    if free_places(db, trip) <= 0:
        return
    waiting = bookings(db, trip["id"], "waiting")
    if any(b["offer"] == "held" for b in waiting):
        return
    candidate = next((b for b in waiting if not b["lapsed"]), None)
    if candidate:
        expires = min(now + service.config.claim_hours * 3600, trip["starts_at"])
        db.run("UPDATE bookings SET offer = 'held', offer_expires = ?, told = 1 WHERE id = ?",
               expires, candidate["id"])
        # An offer never outlasts the point where it opens to everyone.
        late_from = trip["starts_at"] - service.config.late_window_hours * 3600
        service.queue_mail("offer_held", member_of(db, candidate), now, trip,
                           claim_by=service.when(min(expires, late_from)),
                           free=str(free_places(db, trip)))


def _withdraw_offers(service, trip, now):
    """The places have gone: tell everyone who was offered one and did not get it."""
    for booking in bookings(service.db, trip["id"], "waiting"):
        if booking["told"]:
            service.queue_mail("offer_gone", member_of(service.db, booking), now, trip)
    service.db.run("UPDATE bookings SET offer = NULL, offer_expires = NULL, told = 0, "
                   "lapsed = 0 WHERE trip_id = ? AND status = 'waiting'", trip["id"])
