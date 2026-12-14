"""Places and the waiting list.

The rules in one place:
* Until the late window (the last `late_window_hours`), a free place goes straight to the
  first person waiting whose whole booking fits. Those who don't fit keep their spot.
* In the late window nothing moves by itself: everyone waiting is told and the first to
  accept gets it.
* A member and their guest go or wait together.
`settle` applies these, and is run after every change and by the timer.
"""
from . import clock, fields, history, mail, notify
from .errors import Refused

# ---- reading ----------------------------------------------------------------


def size(booking):
    return 2 if booking["guest_name"] is not None else 1


def booking_for(ctx, trip_id, member_id):
    return ctx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                   trip_id, member_id)


def places_taken(ctx, trip_id):
    return ctx.one(
        "SELECT COALESCE(SUM(1 + (guest_name IS NOT NULL)), 0) FROM bookings"
        " WHERE trip_id = ? AND status = 'going'", trip_id,
    )[0]


def free_places(ctx, trip):
    """Negative when an organiser has cut places below the number going."""
    return trip["places"] - places_taken(ctx, trip["id"])


def queue(ctx, trip_id):
    return ctx.all("SELECT * FROM bookings WHERE trip_id = ? AND status = 'waiting' ORDER BY id",
                   trip_id)


def is_late(ctx, trip):
    return ctx.now >= trip["starts_at"] - ctx.config["late_window_hours"] * 3600


def standing(ctx, trip, member_id):
    """Where a member stands on a trip."""
    booking = booking_for(ctx, trip["id"], member_id)
    if booking is None:
        return {"status": "not_signed_up"}
    result = {"status": booking["status"]}
    if booking["status"] == "waiting":
        result["position"] = [row["id"] for row in queue(ctx, trip["id"])].index(booking["id"]) + 1
        result["can_accept"] = bool(
            not trip["cancelled"] and ctx.now < trip["starts_at"] and is_late(ctx, trip)
            and free_places(ctx, trip) >= size(booking))
    if booking["guest_name"] is not None:
        result["guest_name"] = booking["guest_name"]
    return result


def _trip(ctx, trip_id):
    trip = ctx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise Refused("There is no such trip.", 404)
    return trip


def _open_trip(ctx, trip_id):
    trip = _trip(ctx, trip_id)
    if trip["cancelled"]:
        raise Refused("This trip has been cancelled.")
    if ctx.now >= trip["starts_at"]:
        raise Refused("This trip has already started.")
    return trip


def _member(ctx, member_id):
    return ctx.one("SELECT * FROM members WHERE id = ?", member_id)


def _guest_line(booking):
    if booking["guest_name"] is None:
        return ""
    return f"Your guest: {booking['guest_name']}."


def _by_line(actor, member):
    return "An organiser made this change for you." if actor["id"] != member["id"] else ""


def _tell(ctx, kind, trip, member, **options):
    if kind in ("place_free", "reminder"):
        options["expires_at"] = trip["starts_at"]
    notify.send(ctx, kind, member, trip=trip, **options)


# ---- the rules --------------------------------------------------------------


def settle(ctx, trip_id, free_before=None):
    """Bring a trip up to date. `free_before` is the free places before the change."""
    trip = _trip(ctx, trip_id)
    if trip["cancelled"] or ctx.now >= trip["starts_at"]:
        return
    if free_before is None:
        free_before = free_places(ctx, trip)
    if is_late(ctx, trip):
        _offer(ctx, trip, free_before)
    else:
        _promote(ctx, trip)
    _send_reminders(ctx, trip)
    _alert_if_still_empty(ctx, _trip(ctx, trip_id))


def close_offer(ctx, trip_id):
    trip = _trip(ctx, trip_id)
    if not (trip["offer_open"] or trip["empty_alerted"]):
        return  # the timer comes through here constantly, so don't write for nothing
    ctx.run("UPDATE trips SET offer_open = 0, empty_alerted = 0 WHERE id = ?", trip_id)
    ctx.run("UPDATE bookings SET offered = 0 WHERE trip_id = ?", trip_id)
    mail.withdraw(ctx, "place_free", "place_still_empty", trip_id=trip_id)


def _promote(ctx, trip):
    free = free_places(ctx, trip)
    for booking in queue(ctx, trip["id"]):
        if size(booking) <= free:
            free -= size(booking)
            ctx.run("UPDATE bookings SET status = 'going' WHERE id = ?", booking["id"])
            history.record(ctx, None, "moved_off_waiting_list", trip_id=trip["id"],
                           member_id=booking["member_id"])
            _tell(ctx, "promoted", trip, _member(ctx, booking["member_id"]),
                  guest_line=_guest_line(booking))
    close_offer(ctx, trip["id"])


def _offer(ctx, trip, free_before):
    free = free_places(ctx, trip)
    if free <= 0:
        close_offer(ctx, trip["id"])
        return
    waiting = queue(ctx, trip["id"])
    # Tell everyone when a place frees up, or when one is first found open to the list.
    if waiting and (free > max(free_before, 0) or not trip["offer_open"]):
        for booking in waiting:
            line = ""
            if size(booking) > free:
                line = ("Only one place is free. To take it you would need to remove your "
                        "guest first.")
            _tell(ctx, "place_free", trip, _member(ctx, booking["member_id"]), guest_line=line)
        ctx.run("UPDATE trips SET offer_open = 1 WHERE id = ?", trip["id"])
        trip = _trip(ctx, trip["id"])
    if trip["offer_open"]:
        ctx.run("UPDATE bookings SET offered = 1 WHERE trip_id = ? AND status = 'waiting'",
                trip["id"])


def _send_reminders(ctx, trip):
    config = ctx.config
    due = clock.reminder_due(trip["starts_at"], config["zone"], config["reminder_days"],
                             config["reminder_hour"])
    if ctx.now < due:
        return
    for booking in ctx.all(
        "SELECT * FROM bookings WHERE trip_id = ? AND status = 'going'"
        " AND reminded_version != ? ORDER BY id", trip["id"], trip["version"],
    ):
        _tell(ctx, "reminder", trip, _member(ctx, booking["member_id"]),
              guest_line=_guest_line(booking))
        ctx.run("UPDATE bookings SET reminded_version = ? WHERE id = ?",
                trip["version"], booking["id"])


def _alert_if_still_empty(ctx, trip):
    if (trip["offer_open"] and not trip["empty_alerted"]
            and ctx.now >= trip["starts_at"] - ctx.config["empty_place_alert_hours"] * 3600):
        notify.send_to_contacts(ctx, "place_still_empty", trip, expires_at=trip["starts_at"])
        ctx.run("UPDATE trips SET empty_alerted = 1 WHERE id = ?", trip["id"])


def _tell_contacts_of_late_change(ctx, trip_id, member, change):
    trip = _trip(ctx, trip_id)
    if not is_late(ctx, trip):
        return
    free_line = ("A place is now free." if free_places(ctx, trip) > 0
                 else "No place has become free.")
    notify.send_to_contacts(ctx, "late_dropout", trip, about_id=member["id"],
                            change=f"{member['name']} {change}", free_line=free_line)


# ---- what people do ---------------------------------------------------------


def sign_up(ctx, actor, member, trip_id, guest_name=None):
    trip = _open_trip(ctx, trip_id)
    guest = fields.text(guest_name, "The guest's name", required=False, limit=100) or None
    booking = booking_for(ctx, trip_id, member["id"])
    if booking is not None:
        if guest is not None and guest != booking["guest_name"]:
            _set_guest(ctx, actor, member, trip, booking, guest)
        return standing(ctx, _trip(ctx, trip_id), member["id"])

    free = free_places(ctx, trip)
    needed = 1 if guest is None else 2
    # In the late window a free place belongs to those already waiting.
    going = free >= needed and not (is_late(ctx, trip) and queue(ctx, trip_id))
    ctx.run("INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
            trip_id, member["id"], "going" if going else "waiting", guest)
    history.record(ctx, actor["id"], "signed_up" if going else "joined_waiting_list",
                   trip_id=trip_id, member_id=member["id"], guest_name=guest)

    booking = booking_for(ctx, trip_id, member["id"])
    result = standing(ctx, trip, member["id"])
    free_line = ""
    if result.get("can_accept"):
        free_line = "A place is free now: log in and accept it if you can come."
    _tell(ctx, "signed_up" if going else "waiting", trip, member,
          guest_line=_guest_line(booking), by_line=_by_line(actor, member),
          free_line=free_line, position=result.get("position", ""))
    settle(ctx, trip_id, free_places(ctx, trip))
    return standing(ctx, _trip(ctx, trip_id), member["id"])


def _set_guest(ctx, actor, member, trip, booking, guest):
    """Adds or renames the guest of someone already booked."""
    free = free_places(ctx, trip)
    if booking["guest_name"] is None:
        if free < 1:
            raise Refused("The trip is full, so a guest can't be added. Your booking has not "
                          "changed.")
        if booking["status"] == "going" and is_late(ctx, trip) and queue(ctx, trip["id"]):
            raise Refused("The free place is being offered to the waiting list, so a guest "
                          "can't be added. Your booking has not changed.")
    ctx.run("UPDATE bookings SET guest_name = ? WHERE id = ?", guest, booking["id"])
    history.record(ctx, actor["id"], "guest_changed" if booking["guest_name"] else "guest_added",
                   trip_id=trip["id"], member_id=member["id"], guest_name=guest)
    _tell(ctx, "guest_changed", trip, member, guest_line=f"Your guest: {guest}.",
          by_line=_by_line(actor, member))
    settle(ctx, trip["id"], free_places(ctx, trip))


def remove_guest(ctx, actor, member, trip_id):
    trip = _open_trip(ctx, trip_id)
    booking = booking_for(ctx, trip_id, member["id"])
    if booking is not None and booking["guest_name"] is not None:
        free_before = free_places(ctx, trip)
        ctx.run("UPDATE bookings SET guest_name = NULL WHERE id = ?", booking["id"])
        history.record(ctx, actor["id"], "guest_removed", trip_id=trip_id,
                       member_id=member["id"], guest_name=booking["guest_name"])
        _tell(ctx, "guest_removed", trip, member, by_line=_by_line(actor, member))
        _tell_contacts_of_late_change(ctx, trip_id, member, "has removed their guest")
        settle(ctx, trip_id, free_before)
    return standing(ctx, _trip(ctx, trip_id), member["id"])


def drop_out(ctx, actor, member, trip_id):
    """Succeeds even if they aren't on the trip: people click twice."""
    trip = _open_trip(ctx, trip_id)
    booking = booking_for(ctx, trip_id, member["id"])
    if booking is not None:
        free_before = free_places(ctx, trip)
        _delete(ctx, actor, member, booking, "dropped_out")
        _tell(ctx, "dropped_out", trip, member, by_line=_by_line(actor, member))
        _tell_contacts_of_late_change(ctx, trip_id, member, "has dropped out")
        settle(ctx, trip_id, free_before)
    return standing(ctx, _trip(ctx, trip_id), member["id"])


def _delete(ctx, actor, member, booking, action):
    ctx.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    mail.withdraw(ctx, "reminder", "place_free", trip_id=booking["trip_id"],
                  member_id=member["id"])
    history.record(ctx, actor["id"], action, trip_id=booking["trip_id"], member_id=member["id"],
                   guest_name=booking["guest_name"], was=booking["status"])


def release_all(ctx, actor, member):
    """Frees a removed member's places on trips still to come. They aren't emailed."""
    for booking in ctx.all(
        "SELECT b.* FROM bookings b JOIN trips t ON t.id = b.trip_id"
        " WHERE b.member_id = ? AND t.starts_at > ? AND NOT t.cancelled", member["id"], ctx.now,
    ):
        free_before = free_places(ctx, _trip(ctx, booking["trip_id"]))
        _delete(ctx, actor, member, booking, "taken_off_trip")
        _tell_contacts_of_late_change(ctx, booking["trip_id"], member,
                                      "has been removed from the club and taken off the list")
        settle(ctx, booking["trip_id"], free_before)


def accept(ctx, actor, member, trip_id):
    """Take a free place from the waiting list in the late window."""
    trip = _open_trip(ctx, trip_id)
    booking = booking_for(ctx, trip_id, member["id"])
    if booking is None:
        raise Refused("You're not on the waiting list for this trip. Sign up first.")
    if booking["status"] == "going":
        return standing(ctx, trip, member["id"])
    free = free_places(ctx, trip)
    if free <= 0:
        raise Refused("Sorry, that place has been taken. You keep your spot on the waiting list.")
    if free < size(booking):
        raise Refused("There isn't room for both of you. You keep your spot; remove your guest "
                      "if you want to take the place alone.")
    if not is_late(ctx, trip):  # the timer hasn't caught up yet; it will move them
        settle(ctx, trip_id)
        return standing(ctx, trip, member["id"])

    offered = [row for row in queue(ctx, trip_id) if row["offered"] and row["id"] != booking["id"]]
    ctx.run("UPDATE bookings SET status = 'going', offered = 0 WHERE id = ?", booking["id"])
    history.record(ctx, actor["id"], "accepted_place", trip_id=trip_id, member_id=member["id"],
                   guest_name=booking["guest_name"])
    _tell(ctx, "signed_up", trip, member, guest_line=_guest_line(booking),
          by_line=_by_line(actor, member))
    if free_places(ctx, trip) <= 0:
        close_offer(ctx, trip_id)
        for row in offered:
            _tell(ctx, "place_gone", trip, _member(ctx, row["member_id"]))
    settle(ctx, trip_id, free_places(ctx, trip))
    return standing(ctx, _trip(ctx, trip_id), member["id"])
