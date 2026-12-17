"""Places and the waiting list: the club's rules.

- Places go first come, first served. A member and guest always go, or wait, together.
- A freed place goes at once to the first person waiting who fits in it. Someone
  passed over because they need two places keeps their spot.
- In the last hours before a trip (late_window_hours) nothing is given out
  automatically: those who fit are offered it and the first to accept gets it.
- Nobody already going is ever removed by the service.
"""
from . import validate
from .errors import Refused


def size(booking):
    return 2 if booking["guest_name"] is not None else 1


def listing(club, trip_id, state):
    return club.db.all("SELECT * FROM bookings WHERE trip_id = ? AND state = ? ORDER BY seq",
                       trip_id, state)


def booking_for(club, trip_id, member_id):
    return club.db.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                       trip_id, member_id)


def places_taken(club, trip_id):
    return sum(size(b) for b in listing(club, trip_id, "going"))


def free_places(club, trip):
    return trip["places"] - places_taken(club, trip["id"])  # negative if over-full


def fitting(club, trip):
    """Ids of those waiting who would fit in the free places, in order."""
    free = free_places(club, trip)
    return [b["member_id"] for b in listing(club, trip["id"], "waiting") if size(b) <= free]


def position(club, booking):
    ids = [b["member_id"] for b in listing(club, booking["trip_id"], "waiting")]
    return ids.index(booking["member_id"]) + 1


def offered(club, trip, booking):
    return (booking["state"] == "waiting" and not trip["cancelled"] and not club.started(trip)
            and club.late(trip) and size(booking) <= free_places(club, trip))


def status(club, trip_id, member_id):
    booking = booking_for(club, trip_id, member_id)
    if booking is None:
        return {"status": "none"}
    if booking["state"] == "going":
        return {"status": "going"}
    return {"status": "waiting", "position": position(club, booking)}


def status_words(club, trip_id, member_id):
    state = status(club, trip_id, member_id)
    if state["status"] == "going":
        booking = booking_for(club, trip_id, member_id)
        if booking["guest_name"] is None:
            return "You have a place."
        return f"You and your guest {booking['guest_name']} have places."
    if state["status"] == "waiting":
        return f"You are number {state['position']} on the waiting list."
    return ""


def _mail(club, kind, member, trip, **values):
    booking = booking_for(club, trip["id"], member["id"])
    if booking is not None:
        values.setdefault("guest_name", booking["guest_name"] or "")
        if booking["state"] == "waiting":
            values.setdefault("position", position(club, booking))
    values.setdefault("status", status_words(club, trip["id"], member["id"]))
    club.send_trip_mail(kind, member, trip, **values)


def _tell_contacts(club, trip, member, what):
    """Late changes are passed to the trip's contacts, who may need to phone people."""
    for contact in club.contacts(trip["id"]):
        club.send_trip_mail("contact_notice", contact, trip,
                            member_name=member["name"], status=what)


def snapshot(club, trip):
    """Taken before a change, so that settle() can tell what it opened up."""
    return free_places(club, trip), set(fitting(club, trip))


def settle(club, trip_id, before):
    """After a change: fill free places from the waiting list, or offer them."""
    trip = club.trip(trip_id)
    if trip["cancelled"] or club.started(trip):
        return
    if not club.late(trip):
        while ids := fitting(club, trip):
            club.db.run("UPDATE bookings SET state = 'going' WHERE trip_id = ? AND member_id = ?",
                        trip_id, ids[0])
            _mail(club, "promoted", club.member(ids[0]), trip)
        return
    free_before, fitted_before = before
    more_room = free_places(club, trip) > free_before
    for member_id in fitting(club, trip):
        if more_room or member_id not in fitted_before:
            _mail(club, "offer", club.member(member_id), trip)


def _mark_freed(club, trip_id):
    club.db.run("UPDATE trips SET place_freed = 1 WHERE id = ?", trip_id)


def _open_trip(club, trip_id):
    trip = club.trip(trip_id)
    if trip["cancelled"]:
        raise Refused("trip_cancelled", "This trip has been cancelled.")
    if club.started(trip):
        raise Refused("trip_started", "This trip has already started.")
    return trip


def _guest_name(club, value):
    if value is None:
        return None
    name = validate.text(value, "The guest's name", required=False) or None
    if name and club.config.guest_limit < 1:
        raise Refused("guest_limit", "Guests cannot be brought on trips.")
    return name


def sign_up(club, actor, member, trip_id, guest_name=None):
    trip = _open_trip(club, trip_id)
    guest_name = _guest_name(club, guest_name)
    booking = booking_for(club, trip_id, member["id"])
    if booking is not None:
        if guest_name is not None:
            _add_guest(club, actor, member, trip, booking, guest_name)
        return status(club, trip_id, member["id"])

    before = snapshot(club, trip)
    free, fitted = before
    needed = 1 if guest_name is None else 2
    # Nobody jumps ahead of someone waiting who could use the free places.
    state = "going" if needed <= free and not fitted else "waiting"
    seq = club.db.one("SELECT COALESCE(MAX(seq), 0) + 1 AS n FROM bookings")["n"]
    club.db.insert("bookings", trip_id=trip_id, member_id=member["id"], state=state,
                   guest_name=guest_name, seq=seq)
    club.record(actor, "signup", trip_id, member["id"])
    _mail(club, "signup" if state == "going" else "waiting", member, trip)
    if state == "going" and trip["place_freed"] and club.late(trip):
        _tell_contacts(club, trip, member, "has taken a free place")
    settle(club, trip_id, before)
    return status(club, trip_id, member["id"])


def _add_guest(club, actor, member, trip, booking, guest_name):
    if booking["guest_name"] is not None:
        if booking["guest_name"].casefold() == guest_name.casefold():
            return  # the same request twice
        raise Refused("guest_limit", "Only one guest can be brought on a trip.")
    before = snapshot(club, trip)
    free, fitted = before
    if booking["state"] == "going" and (free < 1 or fitted):
        raise Refused("trip_full", "There is no free place for a guest. Your booking is unchanged.")
    club.db.run("UPDATE bookings SET guest_name = ? WHERE trip_id = ? AND member_id = ?",
                guest_name, trip["id"], member["id"])
    club.record(actor, "guest_added", trip["id"], member["id"])
    _mail(club, "guest", member, trip)
    settle(club, trip["id"], before)


def remove_guest(club, actor, member, trip_id):
    trip = _open_trip(club, trip_id)
    booking = booking_for(club, trip_id, member["id"])
    if booking is not None and booking["guest_name"] is not None:
        before = snapshot(club, trip)
        club.db.run("UPDATE bookings SET guest_name = NULL WHERE trip_id = ? AND member_id = ?",
                    trip_id, member["id"])
        if booking["state"] == "going":
            _mark_freed(club, trip_id)
        club.record(actor, "guest_removed", trip_id, member["id"])
        _mail(club, "guest", member, trip)
        settle(club, trip_id, before)
    return status(club, trip_id, member["id"])


def release(club, trip, member):
    """Take a member off a trip and pass on what that frees. Says nothing to the member."""
    booking = booking_for(club, trip["id"], member["id"])
    if booking is None:
        return False
    before = snapshot(club, trip)
    club.db.run("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?", trip["id"], member["id"])
    if booking["state"] == "going":
        _mark_freed(club, trip["id"])
        if club.late(trip):
            _tell_contacts(club, trip, member, "has dropped out")
    settle(club, trip["id"], before)
    return True


def drop_out(club, actor, member, trip_id):
    trip = _open_trip(club, trip_id)
    if booking_for(club, trip_id, member["id"]) is not None:
        club.record(actor, "dropout", trip_id, member["id"])
        _mail(club, "dropout", member, trip, status="")
        release(club, trip, member)
    return {"status": "none"}  # also when they were not on it: people click twice


def accept(club, actor, member, trip_id):
    trip = _open_trip(club, trip_id)
    booking = booking_for(club, trip_id, member["id"])
    if booking is None:
        raise Refused("not_allowed", "Only someone on the waiting list can accept a place.")
    if booking["state"] == "waiting":
        if size(booking) > free_places(club, trip):
            raise Refused("place_gone", "Sorry, the place has gone. You are still on the waiting list.")
        club.db.run("UPDATE bookings SET state = 'going' WHERE trip_id = ? AND member_id = ?",
                    trip_id, member["id"])
        club.record(actor, "accept", trip_id, member["id"])
        _mail(club, "promoted", member, trip)
        if club.late(trip):
            _tell_contacts(club, trip, member, "has taken a free place")
    return status(club, trip_id, member["id"])


def queue_due_reminders(club):
    """One reminder per person, per trip, per start time."""
    trips = club.db.all("SELECT * FROM trips WHERE cancelled = 0")
    for trip in trips:
        if club.started(trip) or club.now() < club.reminder_due(trip):
            continue
        unreminded = club.db.all(
            "SELECT b.member_id FROM bookings b WHERE b.trip_id = ? AND b.state = 'going' "
            "AND NOT EXISTS (SELECT 1 FROM reminders r WHERE r.trip_id = b.trip_id "
            "AND r.member_id = b.member_id AND r.time_version = ?) ORDER BY b.seq",
            trip["id"], trip["time_version"])
        for row in unreminded:
            club.db.insert("reminders", trip_id=trip["id"], member_id=row["member_id"],
                           time_version=trip["time_version"])
            _mail(club, "reminder", club.member(row["member_id"]), trip)
