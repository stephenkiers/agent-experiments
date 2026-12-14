"""Sign-ups, drop-outs, the waiting list and reminders: the rules for places.

Outside the late window, a freed place goes to the first person waiting who
fits. A single place that only people with guests are waiting for is offered to
them one at a time. Inside the late window nothing moves by itself: everyone
waiting is told, and the first to accept gets it.
"""

from .core import ApiError, clean_text

HOUR = 3600


# --- reading the state of a trip ---

def bookings_for(app, trip_id, status):
    """Bookings in queue order, with the member's details."""
    return app.all(
        "SELECT b.*, m.name, m.phone FROM bookings b JOIN members m ON m.id = b.member_id"
        " WHERE b.trip_id = ? AND b.status = ? ORDER BY b.id", trip_id, status)


def size(booking):
    return 2 if booking["guest_name"] is not None else 1


def places_taken(app, trip_id):
    return sum(size(b) for b in bookings_for(app, trip_id, "going"))


def free_places(app, trip):
    """Negative when an organiser has cut places below the number going."""
    return trip["places"] - places_taken(app, trip["id"])


def offer_holder(app, trip_id):
    return app.one("SELECT * FROM bookings WHERE trip_id = ? AND offer_expires IS NOT NULL",
                   trip_id)


def unheld_places(app, trip):
    return free_places(app, trip) - (1 if offer_holder(app, trip["id"]) else 0)


def late_from(app, trip):
    return trip["starts_at"] - app.settings["late_window_hours"] * HOUR


def is_late(app, trip):
    return app.clock.now() >= late_from(app, trip)


def find(app, trip_id, member_id):
    return app.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                   trip_id, member_id)


def status_of(app, trip_id, member_id):
    booking = find(app, trip_id, member_id)
    if booking is None:
        return {"status": "none"}
    if booking["status"] == "going":
        return {"status": "going"}
    queue = [b["member_id"] for b in bookings_for(app, trip_id, "waiting")]
    result = {"status": "waiting", "position": queue.index(member_id) + 1}
    if booking["offer_expires"] is not None:
        result["offered"] = True
        result["offer_expires_at"] = app.clock.local_short(booking["offer_expires"])
    return result


# --- email helpers ---

def _member(app, member_id):
    return app.one("SELECT * FROM members WHERE id = ?", member_id)


def _guest_line(guest_name):
    return f"\n\nYour guest {guest_name} is booked with you." if guest_name is not None else ""


def mail_member(app, kind, trip, member_id, expires_at=None, **values):
    booking = find(app, trip["id"], member_id)
    values.setdefault("guest", _guest_line(booking["guest_name"] if booking else None))
    app.mailer.queue(kind, values, member=_member(app, member_id), trip=trip,
                     expires_at=expires_at)


def _tell_contacts(app, kind, trip, member_id):
    """Late news an organiser may need to act on by phone."""
    member = _member(app, member_id)
    values = {"member": member["name"], "phone": member["phone"] or "none"}
    contacts = app.all(
        "SELECT m.* FROM contacts c JOIN members m ON m.id = c.member_id WHERE c.trip_id = ?",
        trip["id"])
    for contact in contacts:
        if contact["id"] != member_id:
            app.mailer.queue(kind, values, member=contact, trip=trip)
    club = app.settings["club_contact"]
    if not contacts and club:
        app.mailer.queue(kind, {"name": "organiser", **values}, address=club, trip=trip)


def _tell_free_place(app, trip, booking, free):
    kind = "place_free_guest" if size(booking) > free else "place_free"
    mail_member(app, kind, trip, booking["member_id"])


# --- moving the waiting list ---

def _give_place(app, booking_id):
    app.run("UPDATE bookings SET status = 'going', offer_expires = NULL, passed = 0"
            " WHERE id = ?", booking_id)


def _end_offer(app, trip, booking, reason, passed):
    app.run("UPDATE bookings SET offer_expires = NULL, passed = ? WHERE id = ?",
            passed, booking["id"])
    app.record("offer_ended", trip_id=trip["id"], member_id=booking["member_id"], reason=reason)


def settle(app, trip):
    """Bring a trip's waiting list up to date. Safe to call at any time.

    Returns True if it told the waiting list about a free place.
    """
    trip = app.one("SELECT * FROM trips WHERE id = ?", trip["id"])
    if trip["cancelled"] or app.clock.now() >= trip["starts_at"]:
        return False
    if is_late(app, trip):
        return _settle_late(app, trip)
    if trip["announced"]:
        app.run("UPDATE trips SET announced = 0 WHERE id = ?", trip["id"])

    holder = offer_holder(app, trip["id"])
    if holder is not None and holder["offer_expires"] <= app.clock.now():
        _end_offer(app, trip, holder, "not claimed in time", passed=1)
        mail_member(app, "offer_ended", trip, holder["member_id"])

    while True:
        free = free_places(app, trip)
        # Two free places fit anyone, so a held single place no longer blocks.
        available = free if free >= 2 else unheld_places(app, trip)
        next_up = next((b for b in bookings_for(app, trip["id"], "waiting")
                        if size(b) <= available), None)
        if next_up is None:
            break
        _give_place(app, next_up["id"])
        app.record("moved_off_waiting_list", trip_id=trip["id"], member_id=next_up["member_id"])
        mail_member(app, "promoted", trip, next_up["member_id"])

    free = free_places(app, trip)
    holder = offer_holder(app, trip["id"])
    if free <= 0:
        if holder is not None:
            _end_offer(app, trip, holder, "no place free any more", passed=0)
            mail_member(app, "offer_ended", trip, holder["member_id"])
        app.run("UPDATE bookings SET passed = 0 WHERE trip_id = ? AND passed", trip["id"])
    elif holder is None:
        # Anyone still waiting needs more than what is free: offer it singly.
        candidate = next((b for b in bookings_for(app, trip["id"], "waiting")
                          if not b["passed"]), None)
        if candidate is not None:
            _make_offer(app, trip, candidate)
    return False


def _make_offer(app, trip, booking):
    expires = min(app.clock.now() + app.settings["claim_hours"] * HOUR, late_from(app, trip))
    app.run("UPDATE bookings SET offer_expires = ? WHERE id = ?", expires, booking["id"])
    app.record("place_offered", trip_id=trip["id"], member_id=booking["member_id"],
               until=app.clock.local_short(expires))
    mail_member(app, "offer", trip, booking["member_id"], expires_at=expires,
                deadline=app.clock.local_long(expires))


def _settle_late(app, trip):
    # Held offers give way to first-to-accept.
    app.run("UPDATE bookings SET offer_expires = NULL, passed = 0 WHERE trip_id = ?"
            " AND (offer_expires IS NOT NULL OR passed)", trip["id"])
    free = free_places(app, trip)
    waiting = bookings_for(app, trip["id"], "waiting")
    open_places = max(free, 0) if waiting else 0
    announce = open_places > trip["announced"]
    if announce:
        for booking in waiting:
            _tell_free_place(app, trip, booking, free)
    if open_places != trip["announced"]:
        app.run("UPDATE trips SET announced = ? WHERE id = ?", open_places, trip["id"])
    return announce


def send_reminders(app, trip):
    now = app.clock.now()
    due = app.clock.reminder_time(
        trip["starts_at"], app.settings["reminder_days"], app.settings["reminder_hour"])
    if trip["cancelled"] or not due <= now < trip["starts_at"]:
        return
    unsent = app.all(
        "SELECT b.member_id FROM bookings b LEFT JOIN reminders r"
        " ON r.trip_id = b.trip_id AND r.member_id = b.member_id"
        " WHERE b.trip_id = ? AND b.status = 'going'"
        " AND (r.starts_at IS NULL OR r.starts_at != ?) ORDER BY b.id",
        trip["id"], trip["starts_at"])
    for row in unsent:
        app.run("INSERT OR REPLACE INTO reminders VALUES (?, ?, ?)",
                trip["id"], row["member_id"], trip["starts_at"])
        mail_member(app, "reminder", trip, row["member_id"])


def do_timed_work(app):
    """Everything that happens because the clock has moved."""
    for trip in app.all("SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?",
                        app.clock.now()):
        settle(app, trip)
        send_reminders(app, trip)


# --- what members (or organisers for them) do ---

def _require_open(app, trip):
    if app.clock.now() >= trip["starts_at"]:
        raise ApiError(409, "this trip has already started")
    if trip["cancelled"]:
        raise ApiError(409, "this trip has been cancelled")


def _by(actor, member):
    return "" if actor["id"] == member["id"] else " by an organiser"


def signup(app, actor, member, trip, guest_name):
    """Book a place, or change the guest on an existing booking.

    guest_name: None leaves the guest as it is, "" removes it.
    """
    _require_open(app, trip)
    if guest_name is not None:
        guest_name = clean_text(guest_name, "guest_name", 100, required=False)
        if guest_name and not app.settings["max_guests"]:
            raise ApiError(409, "guests are not allowed")
    booking = find(app, trip["id"], member["id"])
    if booking is None:
        _new_booking(app, actor, member, trip, guest_name or None)
    elif guest_name is not None and (guest_name or None) != booking["guest_name"]:
        _change_guest(app, actor, member, trip, booking, guest_name or None)
    return status_of(app, trip["id"], member["id"])


def _new_booking(app, actor, member, trip, guest_name):
    wanted = 2 if guest_name is not None else 1
    late = is_late(app, trip)
    fits = wanted <= unheld_places(app, trip)
    # Late on, a free place belongs to whoever is already waiting to accept it.
    if late and bookings_for(app, trip["id"], "waiting"):
        fits = False
    status = "going" if fits else "waiting"
    app.run("INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
            trip["id"], member["id"], status, guest_name)
    app.record("signed_up" if fits else "joined_waiting_list", actor, trip["id"], member["id"],
               guest_name=guest_name)
    if fits:
        mail_member(app, "signed_up", trip, member["id"], by=_by(actor, member))
        if late:
            _tell_contacts(app, "contact_place_taken", trip, member["id"])
        settle(app, trip)
        return
    mail_member(app, "waiting", trip, member["id"], by=_by(actor, member),
                position=status_of(app, trip["id"], member["id"])["position"])
    announced = settle(app, trip)
    free = free_places(app, trip)
    if late and not announced and free > 0:
        _tell_free_place(app, trip, find(app, trip["id"], member["id"]), free)


def _change_guest(app, actor, member, trip, booking, guest_name):
    if booking["guest_name"] is None:
        going = booking["status"] == "going"
        queue_has_claim = (going and is_late(app, trip)
                           and bookings_for(app, trip["id"], "waiting"))
        if unheld_places(app, trip) < 1 or queue_has_claim:
            raise ApiError(409, "there is no room for a guest; your booking is unchanged")
    app.run("UPDATE bookings SET guest_name = ?, offer_expires = NULL WHERE id = ?"
            if guest_name is None else "UPDATE bookings SET guest_name = ? WHERE id = ?",
            guest_name, booking["id"])
    app.record("guest_changed", actor, trip["id"], member["id"],
               guest_from=booking["guest_name"], guest_to=guest_name)
    line = _guest_line(guest_name) or "\n\nYou are no longer bringing a guest."
    mail_member(app, "guest_changed", trip, member["id"], by=_by(actor, member), guest=line)
    settle(app, trip)


def dropout(app, actor, member, trip):
    booking = find(app, trip["id"], member["id"])
    if booking is None:  # clicking twice is not an error
        return {"status": "none"}
    _require_open(app, trip)
    mail_member(app, "dropped_out", trip, member["id"], by=_by(actor, member))
    _delete_booking(app, actor, member, trip, booking, "dropped_out")
    return {"status": "none"}


def _delete_booking(app, actor, member, trip, booking, action):
    app.run("DELETE FROM bookings WHERE id = ?", booking["id"])
    app.record(action, actor, trip["id"], member["id"], was=booking["status"],
               guest_name=booking["guest_name"])
    if booking["status"] == "going" and is_late(app, trip):
        _tell_contacts(app, "contact_dropout", trip, member["id"])
    settle(app, trip)


def release_all(app, actor, member):
    """Free a removed member's places on trips that have not started."""
    trips = app.all(
        "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id"
        " WHERE b.member_id = ? AND t.cancelled = 0 AND t.starts_at > ?",
        member["id"], app.clock.now())
    for trip in trips:
        booking = find(app, trip["id"], member["id"])
        _delete_booking(app, actor, member, trip, booking, "place_released")


def accept(app, actor, member, trip):
    _require_open(app, trip)
    booking = find(app, trip["id"], member["id"])
    if booking is not None and booking["status"] == "going":
        return {"status": "going"}
    if booking is None:
        raise ApiError(409, "no place is being offered to you")
    late = is_late(app, trip)
    if late:
        free = free_places(app, trip)
        if free <= 0:
            raise ApiError(409, "no place is free; someone else may have taken it")
        if size(booking) > free:
            raise ApiError(409, "there is room for one only: remove your guest, then accept")
    elif booking["offer_expires"] is None:
        raise ApiError(409, "no place is being offered to you")
    else:  # a single-place offer is taken without the guest
        app.run("UPDATE bookings SET guest_name = NULL WHERE id = ?", booking["id"])
    _give_place(app, booking["id"])
    app.record("accepted_place", actor, trip["id"], member["id"],
               guest_left_off=None if late else booking["guest_name"])
    mail_member(app, "signed_up", trip, member["id"], by=_by(actor, member))
    if late:
        _tell_contacts(app, "contact_place_taken", trip, member["id"])
    settle(app, trip)
    return {"status": "going"}
