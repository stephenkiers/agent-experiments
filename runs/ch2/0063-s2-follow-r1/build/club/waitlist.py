"""Places, the waiting list, and everything that happens as time passes.

The rules:
* More than `late_window_hours` before a trip, free places go to waiting
  bookings automatically, in order. A member with a guest needs two places; if
  only one is free they are passed over but keep their position.
* If one place is free and only pairs are waiting, it is offered to the first of
  them, to take without the guest, for `claim_hours`. Nobody else can have it
  meanwhile. If the offer runs out it goes to the next pair, then is open to all.
* Within `late_window_hours`, nobody is moved up. Everyone waiting is emailed and
  the first to accept gets the place.
* Once a trip has started, or is cancelled, nothing moves.

`run_due` applies these rules and sends timed emails. It is called before and
after every request and several times a second, and is safe to repeat.
"""

from datetime import datetime, time, timedelta

HOUR = 3600


def size(booking):
    return 2 if booking["guest_name"] else 1


def bookings(app, trip_id, status):
    """Active bookings on a trip, in queue order, with the member's details."""
    return app.db.execute(
        "SELECT b.*, m.name, m.phone, m.email FROM bookings b "
        "JOIN members m ON m.id = b.member_id "
        "WHERE b.trip_id = ? AND b.status = ? ORDER BY b.id",
        (trip_id, status),
    ).fetchall()


def places_taken(app, trip_id):
    return sum(size(b) for b in bookings(app, trip_id, "going"))


def free_places(app, trip):
    """Negative when an organiser has cut places below the number going."""
    return trip["places"] - places_taken(app, trip["id"])


def in_late_window(app, trip, now):
    return now >= trip["starts_at"] - app.config.late_window_hours * HOUR


def offer_open(app, trip_id):
    return any(b["offer_until"] is not None for b in bookings(app, trip_id, "waiting"))


def can_take_directly(app, trip, wanted, now):
    """May someone not already queuing have `wanted` places straight away?"""
    held = 1 if offer_open(app, trip["id"]) else 0
    if wanted > free_places(app, trip) - held:
        return False
    # Late on, a free place goes to whoever accepts first among those waiting,
    # so a newcomer joins them instead of walking past them.
    return not (in_late_window(app, trip, now) and bookings(app, trip["id"], "waiting"))


def give_place(app, booking_id, keep_guest=True):
    app.db.execute(
        "UPDATE bookings SET status = 'going', offer_until = NULL, lapsed = 0, told = 0, "
        "guest_name = CASE WHEN ? THEN guest_name END WHERE id = ?",
        (keep_guest, booking_id),
    )


def reminder_time(app, starts_at):
    zone = app.config.zone
    day = datetime.fromtimestamp(starts_at, zone).date() - timedelta(days=app.config.reminder_days)
    return datetime.combine(day, time(app.config.reminder_hour), zone).timestamp()


def alert_time(app, starts_at):
    return starts_at - app.config.empty_place_alert_hours * HOUR


def run_due(app, now):
    trips = app.db.execute(
        "SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?", (now,)
    ).fetchall()
    for trip in trips:
        _fill_places(app, trip, now)
        _send_reminders(app, trip, now)
        _send_empty_place_alert(app, trip, now)


def _fill_places(app, trip, now):
    db = app.db
    free = free_places(app, trip)
    if free <= 0:
        db.execute("UPDATE bookings SET lapsed = 0 WHERE trip_id = ? AND lapsed", (trip["id"],))
    if free > trip["last_free"]:  # a new vacancy is news again
        db.execute("UPDATE bookings SET told = 0 WHERE trip_id = ? AND told", (trip["id"],))

    if in_late_window(app, trip, now):
        db.execute(
            "UPDATE bookings SET offer_until = NULL WHERE trip_id = ? AND offer_until IS NOT NULL",
            (trip["id"],),
        )
        if free > 0:
            _tell_waiting(app, trip)
    else:
        db.execute("UPDATE bookings SET told = 0 WHERE trip_id = ? AND told", (trip["id"],))
        _move_up(app, trip, now)

    free = free_places(app, trip)
    if free != trip["last_free"]:
        db.execute("UPDATE trips SET last_free = ? WHERE id = ?", (free, trip["id"]))


def _tell_waiting(app, trip):
    for booking in bookings(app, trip["id"], "waiting"):
        if booking["told"]:
            continue
        alone = ""
        if booking["guest_name"]:
            alone = (
                " If there is only one place when you accept, it is for you alone, "
                f"without {booking['guest_name']}."
            )
        app.mail.queue(
            booking["email"],
            "place_free",
            f"A place is free: {trip['title']}",
            f"Hello {booking['name']},\n\nA place has come free on {trip['title']}, "
            f"{app.mail.when(trip['starts_at'])}. The first person waiting to accept it "
            f"gets it: log in and accept.{alone}",
        )
        app.db.execute("UPDATE bookings SET told = 1 WHERE id = ?", (booking["id"],))


def _move_up(app, trip, now):
    db = app.db
    free = free_places(app, trip)
    for booking in bookings(app, trip["id"], "waiting"):
        if booking["offer_until"] is None:
            continue
        if now >= booking["offer_until"]:
            db.execute(
                "UPDATE bookings SET offer_until = NULL, lapsed = 1 WHERE id = ?", (booking["id"],)
            )
        elif free != 1 or size(booking) == 1:  # the offer no longer makes sense
            db.execute("UPDATE bookings SET offer_until = NULL WHERE id = ?", (booking["id"],))
    if offer_open(app, trip["id"]):
        return

    for booking in bookings(app, trip["id"], "waiting"):
        if size(booking) <= free:
            give_place(app, booking["id"])
            free -= size(booking)
            _announce_move_up(app, trip, booking)

    if free != 1:
        return
    # Anyone still waiting needs two places.
    for booking in bookings(app, trip["id"], "waiting"):
        if not booking["lapsed"]:
            _offer_one_place(app, trip, booking, now)
            return


def _announce_move_up(app, trip, booking):
    with_guest = f" and {booking['guest_name']}" if booking["guest_name"] else ""
    app.mail.queue(
        booking["email"],
        "promoted",
        f"You have a place: {trip['title']}",
        f"Hello {booking['name']},\n\nGood news: you{with_guest} have moved off the waiting "
        f"list and have a place on {trip['title']}, {app.mail.when(trip['starts_at'])}.\n\n"
        "If you can no longer come, please drop out so someone else can.",
    )


def _offer_one_place(app, trip, booking, now):
    late_starts = trip["starts_at"] - app.config.late_window_hours * HOUR
    until = min(now + app.config.claim_hours * HOUR, late_starts)
    app.db.execute("UPDATE bookings SET offer_until = ? WHERE id = ?", (until, booking["id"]))
    app.mail.queue(
        booking["email"],
        "offer",
        f"One place is free: {trip['title']}",
        f"Hello {booking['name']},\n\nOne place is free on {trip['title']}, "
        f"{app.mail.when(trip['starts_at'])}. You may take it for yourself, without "
        f"{booking['guest_name']}: log in and accept by {app.mail.when(until)}.\n\n"
        "If you would rather wait for two places, do nothing. You keep your place in the queue.",
    )


def _send_reminders(app, trip, now):
    if now < reminder_time(app, trip["starts_at"]):
        return
    for booking in bookings(app, trip["id"], "going"):
        added = app.db.execute(
            "INSERT OR IGNORE INTO reminded VALUES (?, ?)", (trip["id"], booking["member_id"])
        )
        if not added.rowcount:
            continue
        guest = f" Your guest: {booking['guest_name']}." if booking["guest_name"] else ""
        app.mail.queue(
            booking["email"],
            "reminder",
            f"Reminder: {trip['title']}",
            f"Hello {booking['name']},\n\nYou have a place on {trip['title']}, "
            f"{app.mail.when(trip['starts_at'])}.{guest}\n\n"
            "If you can't come, please drop out so someone else can.",
        )


def _send_empty_place_alert(app, trip, now):
    free = free_places(app, trip)
    if trip["alerted"] or free <= 0 or now < alert_time(app, trip["starts_at"]):
        return
    contacts = app.db.execute(
        "SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id "
        "WHERE c.trip_id = ? AND m.active = 1 AND m.organiser = 1",
        (trip["id"],),
    ).fetchall()
    waiting = len(bookings(app, trip["id"], "waiting"))
    for to in [c["email"] for c in contacts] or [app.config.club_contact]:
        app.mail.queue(
            to,
            "empty_place",
            f"Empty places: {trip['title']}",
            f"{trip['title']}, {app.mail.when(trip['starts_at'])}, still has empty places: "
            f"{free} of {trip['places']}. Bookings on the waiting list: {waiting}.",
        )
    app.db.execute("UPDATE trips SET alerted = 1 WHERE id = ?", (trip["id"],))
