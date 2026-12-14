"""Sign-ups, the waiting list, and who is moved up when.

The rules in one place:
- A booking is a member plus any guests. It gets places all together or not at all.
- Outside the late window (the last `late_window_hours`), free places go at once
  to the first waiting bookings that fit.
- Inside it nobody is moved up. Everyone waiting is emailed when a place frees,
  and the first to accept gets it.
- A trip may be over-full (places reduced); nobody is ever removed for that.
"""
import json

from . import mail, notices, validate
from .clock import HOUR
from .errors import Refused, conflict


def size(booking):
    return 1 + len(json.loads(booking["guests"]))


def places_taken(ctx, trip_id):
    return sum(size(b) for b in of_trip(ctx, trip_id, "going"))


def free_places(ctx, trip):
    """Negative when the trip is over-full."""
    return trip["places"] - places_taken(ctx, trip["id"])


def of_trip(ctx, trip_id, status):
    """Bookings with the member's details, in queue order."""
    return ctx.db.execute(
        "SELECT b.*, m.name, m.email, m.phone FROM bookings b "
        "JOIN members m ON m.id = b.member_id "
        "WHERE b.trip_id = ? AND b.status = ? ORDER BY b.id",
        (trip_id, status),
    ).fetchall()


def find(ctx, trip_id, member_id):
    return ctx.db.execute(
        "SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?", (trip_id, member_id)
    ).fetchone()


def standing(ctx, trip_id, member_id):
    """Where a member stands: {"status": going | waiting | none, ...}."""
    booking = find(ctx, trip_id, member_id)
    if booking is None:
        return {"status": "none"}
    if booking["status"] == "going":
        return {"status": "going"}
    ahead = ctx.db.execute(
        "SELECT COUNT(*) FROM bookings WHERE trip_id = ? AND status = 'waiting' AND id < ?",
        (trip_id, booking["id"]),
    ).fetchone()[0]
    return {"status": "waiting", "position": ahead + 1}


def in_late_window(ctx, trip):
    return trip["starts_at"] - ctx.now <= ctx.config.late_window_hours * HOUR


def check_open(ctx, trip):
    if trip["cancelled"]:
        raise conflict("This trip has been cancelled.")
    if ctx.now >= trip["starts_at"]:
        raise conflict("This trip has already started.")


def claim_expired(ctx, booking):
    """An offer can be accepted for `claim_hours` after the latest email about it."""
    offered = booking["offered_at"]
    return offered is not None and ctx.now - offered >= ctx.config.claim_hours * HOUR


def settle(ctx, trip, free_before):
    """Call after anything that may have freed places or moved the start time."""
    if trip["cancelled"] or ctx.now >= trip["starts_at"]:
        return
    free = free_places(ctx, trip)
    if not in_late_window(ctx, trip):
        for booking in of_trip(ctx, trip["id"], "waiting"):
            if size(booking) <= free:  # one that does not fit keeps its turn
                free -= size(booking)
                _set(ctx, booking, status="going", offered_at=None)
                notices.moved_up(ctx, trip, booking)
    elif free > max(free_before, 0):
        for booking in of_trip(ctx, trip["id"], "waiting"):
            _set(ctx, booking, offered_at=ctx.now)
            notices.offer(ctx, trip, booking, free)


def _set(ctx, booking, **changes):
    columns = ", ".join(f"{name} = ?" for name in changes)  # names come from this file only
    ctx.db.execute(
        f"UPDATE bookings SET {columns} WHERE id = ?", (*changes.values(), booking["id"])
    )


def _requested_guests(ctx, data):
    """The guest list asked for, or None if the request does not mention guests."""
    if data.get("guest_names") is not None:
        names = data["guest_names"]
        if not isinstance(names, list):
            raise Refused("guest_names must be a list of names.")
    elif data.get("guest_name") is not None:
        names = [data["guest_name"]]
    else:
        return None
    cleaned = [validate.text(n, "the guest's name", required=False) for n in names]
    return [name for name in cleaned if name]


def _check_guest_limit(ctx, guests):
    limit = ctx.config.guest_limit
    if len(guests) > limit:
        if not limit:
            raise conflict("Guests cannot be brought on trips.")
        raise conflict(f"You can bring at most {limit} guest{'s' if limit > 1 else ''} on a trip.")


def sign_up(ctx, trip, member, data, by_organiser):
    """Sign up, or change the guests on an existing booking."""
    check_open(ctx, trip)
    guests = _requested_guests(ctx, data)
    booking = find(ctx, trip["id"], member["id"])
    free = free_places(ctx, trip)

    if booking is None:
        guests = guests or []
        _check_guest_limit(ctx, guests)
        wanted = 1 + len(guests)
        # Someone already waiting who would fit comes first.
        queue_has_claim = any(
            size(b) <= free and not claim_expired(ctx, b)
            for b in of_trip(ctx, trip["id"], "waiting")
        )
        status = "going" if wanted <= free and not queue_has_claim else "waiting"
        offered = ctx.now if status == "waiting" and free > 0 and in_late_window(ctx, trip) else None
        ctx.db.execute(
            "INSERT INTO bookings (trip_id, member_id, status, guests, offered_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (trip["id"], member["id"], status, json.dumps(guests), offered),
        )
        notices.signed_up(
            ctx, trip, member, standing(ctx, trip["id"], member["id"]), guests,
            free if offered else 0, by_organiser,
        )
    elif guests is not None and guests != json.loads(booking["guests"]):
        extra = 1 + len(guests) - size(booking)
        if extra > 0:
            _check_guest_limit(ctx, guests)
            if booking["status"] == "going" and extra > free:
                raise conflict(
                    "There is no free place for a guest. Your own place has not changed."
                )
        _set(ctx, booking, guests=json.dumps(guests))
        notices.guests_changed(
            ctx, trip, member, standing(ctx, trip["id"], member["id"]), guests, by_organiser
        )
        settle(ctx, trip, free)

    return standing(ctx, trip["id"], member["id"])


def drop_out(ctx, trip, member, by_organiser):
    check_open(ctx, trip)
    booking = find(ctx, trip["id"], member["id"])
    if booking is not None:  # dropping out twice is fine
        free = free_places(ctx, trip)
        ctx.db.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
        notices.dropped_out(ctx, trip, member, json.loads(booking["guests"]), by_organiser)
        _after_leaving(ctx, trip, member, booking, free)
    return {"status": "none"}


def _after_leaving(ctx, trip, member, booking, free_before):
    if booking["status"] == "going" and in_late_window(ctx, trip):
        notices.late_dropout(ctx, trip, member, size(booking), free_places(ctx, trip))
    settle(ctx, trip, free_before)


def accept(ctx, trip, member, by_organiser):
    """Take a free place from the waiting list. Accepting twice is fine."""
    check_open(ctx, trip)
    booking = find(ctx, trip["id"], member["id"])
    if booking is None:
        raise conflict("You are not on the waiting list for this trip.")
    if booking["status"] == "waiting":
        if size(booking) > free_places(ctx, trip):
            raise conflict(
                "There are not enough free places for your booking. You are still on the "
                "waiting list."
            )
        if claim_expired(ctx, booking):
            raise conflict("The time to accept that place has passed.")
        _set(ctx, booking, status="going", offered_at=None)
        notices.accepted(ctx, trip, member, json.loads(booking["guests"]), by_organiser)
    return {"status": "going"}


def remove_from_upcoming(ctx, member):
    """For a member being removed from the club. They are sent nothing."""
    rows = ctx.db.execute(
        "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id "
        "WHERE b.member_id = ? AND t.starts_at > ? ORDER BY t.starts_at",
        (member["id"], ctx.now),
    ).fetchall()
    for trip in rows:
        booking = find(ctx, trip["id"], member["id"])
        free = free_places(ctx, trip)
        ctx.db.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
        if not trip["cancelled"]:
            _after_leaving(ctx, trip, member, booking, free)
