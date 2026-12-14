"""Who gets a free place, and when. All the rules that move bookings along live here.

`settle` brings one trip up to date and is safe to call at any time: with nothing changed it does
nothing. It is called after every change and by the timer.

Before the late window (the last `late_window_hours` before the start):
  * a free place goes to the first waiting booking that fits it;
  * if one place is left and everyone waiting has a guest, the first in line is offered it without
    the guest for `claim_hours`, then the next; meanwhile the place is held.
In the late window nobody is moved up: everyone waiting is emailed, and the first to accept gets it.
"""
from datetime import timedelta

from .clock import parse, stamp

OFFER_MAIL = ("offer", "free_place", "gone")


def size(booking):
    return 2 if booking["guest_name"] else 1


def trip_by_id(db, trip_id):
    return db.one("SELECT * FROM trips WHERE id = ?", trip_id)


def booking_by_id(db, booking_id):
    return db.one("SELECT * FROM bookings WHERE id = ?", booking_id)


def booking_for(db, trip_id, member_id):
    return db.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                  trip_id, member_id)


def going(db, trip_id):
    return db.all("SELECT * FROM bookings WHERE trip_id = ? AND going = 1 ORDER BY id", trip_id)


def waiting(db, trip_id):
    return db.all("SELECT * FROM bookings WHERE trip_id = ? AND going = 0 ORDER BY id", trip_id)


def position(db, booking):
    return db.one("SELECT COUNT(*) AS n FROM bookings WHERE trip_id = ? AND going = 0 "
                  "AND id <= ?", booking["trip_id"], booking["id"])["n"]


def taken(db, trip_id):
    return sum(size(b) for b in going(db, trip_id))


def free_places(db, trip):
    """Negative when an organiser has cut the places below the number going."""
    return trip["places"] - taken(db, trip["id"])


def places_text(count):
    return "1 place is" if count == 1 else f"{count} places are"


def who_is_going(booking):
    if booking["guest_name"]:
        return f"You and your guest {booking['guest_name']} are both going."
    return "You are going."


def offer_deadline(op, trip):
    return min(parse(trip["offer_made_at"]) + timedelta(hours=op.config["claim_hours"]),
               op.late_from(trip))


def end_offer(op, trip):
    if trip["offer_booking_id"] is None:
        return
    holder = booking_by_id(op.db, trip["offer_booking_id"])
    if holder:
        op.withdraw(holder["member_id"], trip["id"], ["offer"])
    op.db.run("UPDATE trips SET offer_booking_id = NULL, offer_made_at = NULL WHERE id = ?",
              trip["id"])


def promote(op, booking, drop_guest=False):
    """Give a waiting booking its place. The caller sends whatever email fits."""
    if trip_by_id(op.db, booking["trip_id"])["offer_booking_id"] == booking["id"]:
        end_offer(op, trip_by_id(op.db, booking["trip_id"]))
    op.withdraw(booking["member_id"], booking["trip_id"], ("waiting",) + OFFER_MAIL)
    op.db.run("UPDATE bookings SET going = 1, passed = 0, told = 0, guest_name = ? WHERE id = ?",
              None if drop_guest else booking["guest_name"], booking["id"])
    return booking_by_id(op.db, booking["id"])


def send_gone(op, trip, booking):
    op.withdraw(booking["member_id"], trip["id"], OFFER_MAIL)
    op.send("gone", op.member(booking["member_id"]), trip,
            position=position(op.db, booking))


def settle(op, trip_id, confirm=None, confirming=None):
    """Bring a trip's places up to date.

    `confirming` is the id of a booking just made; `confirm` sends its confirmation once it is
    known whether it got a place, ahead of any offer.
    """
    trip = trip_by_id(op.db, trip_id)
    if trip["cancelled"] or op.started(trip):
        return
    if op.is_late(trip):
        if confirm:
            confirm()
        _settle_late(op, trip)
    else:
        _settle_early(op, trip, confirm, confirming)


def _settle_early(op, trip, confirm, confirming):
    db, trip_id = op.db, trip["id"]
    held = False
    lost = None  # someone whose offer is withdrawn before its time
    if trip["offer_booking_id"] is not None:
        holder = booking_by_id(db, trip["offer_booking_id"])
        if holder is None or holder["going"]:
            end_offer(op, trip)
        elif free_places(db, trip) != 1 or not holder["guest_name"]:
            lost = holder
            end_offer(op, trip)
        elif op.now >= offer_deadline(op, trip):
            db.run("UPDATE bookings SET passed = 1 WHERE id = ?", holder["id"])
            end_offer(op, trip)
        else:
            held = True

    while not held:
        free = free_places(db, trip)
        fits = next((b for b in waiting(db, trip_id) if size(b) <= free), None)
        if fits is None:
            break
        booking = promote(op, fits)
        if booking["id"] != confirming:
            op.record(None, "moved_up", trip_id, booking["member_id"])
            op.send("promoted", op.member(booking["member_id"]), trip,
                    who_is_going=who_is_going(booking), organiser_note="")
    if confirm:
        confirm()

    if free_places(db, trip) <= 0:
        db.run("UPDATE bookings SET passed = 0 WHERE trip_id = ? AND passed != 0", trip_id)
        if lost and booking_by_id(db, lost["id"])["going"] == 0:
            send_gone(op, trip, booking_by_id(db, lost["id"]))
    elif not held:
        _offer_lone_place(op, trip)

    # Anyone still told of a free place from a late window the trip has since moved out of.
    offered_to = trip_by_id(db, trip_id)["offer_booking_id"]
    for booking in waiting(db, trip_id):
        if booking["told"] and booking["id"] != offered_to:
            send_gone(op, trip, booking)
    db.run("UPDATE bookings SET told = 0 WHERE trip_id = ? AND told != 0", trip_id)
    _set_announced(db, trip_id, 0)


def _set_announced(db, trip_id, count):
    # Writes only on a change: this runs on every tick of the timer.
    db.run("UPDATE trips SET announced = ? WHERE id = ? AND announced != ?", count, trip_id, count)


def _offer_lone_place(op, trip):
    # Nobody waiting fits, so anyone here has a guest and there is exactly one place.
    booking = next((b for b in waiting(op.db, trip["id"]) if not b["passed"]), None)
    if booking is None:
        return
    op.db.run("UPDATE trips SET offer_booking_id = ?, offer_made_at = ? WHERE id = ?",
              booking["id"], stamp(op.now), trip["id"])
    op.withdraw(booking["member_id"], trip["id"], OFFER_MAIL)
    op.send("offer", op.member(booking["member_id"]), trip,
            expires_at=trip["starts_at"], guest=booking["guest_name"],
            deadline=op.when(offer_deadline(op, trip_by_id(op.db, trip["id"]))))


def _settle_late(op, trip):
    db, trip_id = op.db, trip["id"]
    if trip["offer_booking_id"] is not None:
        holder = booking_by_id(db, trip["offer_booking_id"])
        if holder:
            # So that they hear it has gone, if there is no longer a place.
            db.run("UPDATE bookings SET told = 1 WHERE id = ?", holder["id"])
        end_offer(op, trip)

    free = free_places(db, trip)
    queue = waiting(db, trip_id)
    if free <= 0:
        for booking in queue:
            if booking["told"]:
                send_gone(op, trip, booking)
        db.run("UPDATE bookings SET told = 0, passed = 0 WHERE trip_id = ? "
               "AND (told != 0 OR passed != 0)", trip_id)
        _set_announced(db, trip_id, 0)
        return
    if not queue:
        _set_announced(db, trip_id, 0)
        return

    if free > trip["announced"]:
        db.run("UPDATE bookings SET told = 0 WHERE trip_id = ?", trip_id)
        queue = waiting(db, trip_id)
        op.notify_contacts(trip_id, f"{places_text(free)} free and offered to the waiting list; "
                                    "the first to accept gets it.")
    for booking in queue:
        only_alone = bool(booking["guest_name"]) and free == 1
        # `told` is the number of places they heard of. Tell them again if accepting now means
        # leaving their guest behind and they were not warned.
        if booking["told"] and not (only_alone and booking["told"] > 1):
            continue
        op.withdraw(booking["member_id"], trip_id, OFFER_MAIL)
        op.send("free_place_without_guest" if only_alone else "free_place",
                op.member(booking["member_id"]), trip, expires_at=trip["starts_at"],
                free_places=places_text(free), guest=booking["guest_name"])
        db.run("UPDATE bookings SET told = ? WHERE id = ?", free, booking["id"])
    _set_announced(db, trip_id, free)


def remind(op, trip_id):
    """One reminder for each place-holder and start time, once it is due."""
    trip = trip_by_id(op.db, trip_id)
    if trip["cancelled"] or op.started(trip) or not op.reminder_due(trip):
        return
    for booking in going(op.db, trip_id):
        if booking["reminded_for"] == trip["starts_at"]:
            continue
        op.send("reminder", op.member(booking["member_id"]), trip, expires_at=trip["starts_at"])
        op.db.run("UPDATE bookings SET reminded_for = ? WHERE id = ?",
                  trip["starts_at"], booking["id"])


def update(op, trip_id, **kwargs):
    settle(op, trip_id, **kwargs)
    remind(op, trip_id)
