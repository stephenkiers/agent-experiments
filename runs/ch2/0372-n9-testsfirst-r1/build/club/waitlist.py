"""Who gets a free place. All the rules for that are here.

* A booking takes one place, or two with a guest; the two never split up.
* Freed places go to the waiting list, first come first served. A booking too
  big for what is free is passed over but keeps its spot.
* One place free and only member-plus-guest bookings waiting: it is offered to
  them one at a time, for claim_hours, to take without the guest.
* In the last late_window_hours nobody is moved up: everyone who could take a
  free place is emailed and the first to accept gets it.
"""
import datetime as dt

from . import clock


def size(booking):
    return 2 if booking["guest_name"] is not None else 1


def taken(ctx, trip_id):
    return ctx.one(
        "SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) FROM bookings"
        " WHERE trip_id = ? AND status = 'going'", trip_id)[0]


def waiting(ctx, trip_id):
    return ctx.all("SELECT * FROM bookings WHERE trip_id = ? AND status = 'waiting' ORDER BY id",
                   trip_id)


def booking_of(ctx, trip_id, member_id):
    return ctx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", trip_id, member_id)


def position(ctx, booking):
    return ctx.one("SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting'"
                   " AND id <= ?", booking["trip_id"], booking["id"])[0]


def in_late_window(ctx, trip):
    opens = clock.parse(trip["starts_at"]) - dt.timedelta(hours=ctx.config.late_window_hours)
    return ctx.now >= opens


def unreserved(ctx, trip, not_counting=None):
    """Free places, less any held by an offer to someone else."""
    held = ctx.one("SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting'"
                   " AND offer_expires_at IS NOT NULL AND id IS NOT ?",
                   trip["id"], not_counting)[0]
    return trip["places"] - taken(ctx, trip["id"]) - held


def can_take_at_once(ctx, trip, places_wanted):
    """May someone who is not yet queued have this many places now?"""
    if in_late_window(ctx, trip) and waiting(ctx, trip["id"]):
        return False   # no jumping in ahead of the people waiting
    return unreserved(ctx, trip) >= places_wanted


def late_eligible(ctx, trip):
    """Inside the late window: the waiting bookings that may accept now."""
    free = trip["places"] - taken(ctx, trip["id"])
    if free <= 0:
        return []
    queue = waiting(ctx, trip["id"])
    # With one place and nobody who fits it, guest bookings may take it alone.
    return [b for b in queue if size(b) <= free] or queue


def give_place(ctx, booking, keep_guest=True):
    ctx.run("UPDATE bookings SET status = 'going', offer_expires_at = NULL, offer_lapsed = 0,"
            " told_free = 0, guest_name = ? WHERE id = ?",
            booking["guest_name"] if keep_guest else None, booking["id"])


def settle(ctx, trip_id):
    """Bring a trip's waiting list up to date. Call after any change, and as
    time passes; calling it again with nothing changed does nothing."""
    trip = ctx.trip(trip_id)
    if trip is None or trip["cancelled"] or ctx.started(trip):
        return
    late = in_late_window(ctx, trip)
    ctx.run("UPDATE bookings SET offer_lapsed = 1, offer_expires_at = NULL"
            " WHERE trip_id = ? AND offer_expires_at <= ?", trip_id, clock.stamp(ctx.now))
    if not late:
        _promote(ctx, trip)

    free = trip["places"] - taken(ctx, trip_id)
    if free <= 0:   # the vacancy is filled: the next one starts afresh
        ctx.run("UPDATE bookings SET offer_expires_at = NULL, offer_lapsed = 0, told_free = 0"
                " WHERE trip_id = ?", trip_id)
    elif late:
        _announce(ctx, trip, free)
    else:
        ctx.run("UPDATE bookings SET told_free = 0 WHERE trip_id = ?", trip_id)
        _offer(ctx, trip)


def _promote(ctx, trip):
    """Move up, in order, everyone who fits."""
    for booking in waiting(ctx, trip["id"]):
        free = trip["places"] - taken(ctx, trip["id"])
        if size(booking) == 1:
            free = unreserved(ctx, trip, not_counting=booking["id"])
        if size(booking) <= free:
            give_place(ctx, booking)
            ctx.email(ctx.member(booking["member_id"]), "promoted", trip,
                      guest_name=booking["guest_name"])


def _offer(ctx, trip):
    if unreserved(ctx, trip) < 1:
        return
    for booking in waiting(ctx, trip["id"]):
        if size(booking) == 2 and not booking["offer_lapsed"]:
            expires = min(ctx.now + dt.timedelta(hours=ctx.config.claim_hours),
                          clock.parse(trip["starts_at"])
                          - dt.timedelta(hours=ctx.config.late_window_hours))
            ctx.run("UPDATE bookings SET offer_expires_at = ? WHERE id = ?",
                    clock.stamp(expires), booking["id"])
            ctx.email(ctx.member(booking["member_id"]), "offer", trip,
                      guest_name=booking["guest_name"],
                      deadline=clock.in_words(expires, ctx.config.zone))
            return


def _announce(ctx, trip, free):
    """Late window: tell each eligible person when there are more free places
    than they last heard of."""
    ctx.run("UPDATE bookings SET offer_expires_at = NULL, told_free = MIN(told_free, ?)"
            " WHERE trip_id = ?", free, trip["id"])
    for booking in late_eligible(ctx, trip):
        if booking["told_free"] < free:
            ctx.run("UPDATE bookings SET told_free = ? WHERE id = ?", free, booking["id"])
            guest = booking["guest_name"] if size(booking) > free else None
            ctx.email(ctx.member(booking["member_id"]), "place_free", trip, guest_name=guest)
