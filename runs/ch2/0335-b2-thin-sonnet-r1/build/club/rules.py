"""Who gets a place, and what happens as a trip gets closer.

Everything here runs inside a transaction. `settle` brings one trip up to date
with the clock; it is safe to call as often as we like.
"""
from datetime import datetime, time, timedelta

from . import clock

ACCEPT_NOTE = " A place is free now: log in and accept it if you want it."


def size(booking):
    return 2 if booking["guest_name"] else 1


def bookings(db, trip_id, status=None):
    """Bookings in queue order, each joined with its member's details."""
    return db.execute(
        "SELECT b.*, m.name, m.email, m.phone FROM bookings b "
        "JOIN members m ON m.id = b.member_id "
        "WHERE b.trip_id = ? AND b.status = coalesce(?, b.status) ORDER BY b.id",
        (trip_id, status)).fetchall()


def booking_of(db, trip_id, member_id):
    return db.execute("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                      (trip_id, member_id)).fetchone()


def position(db, booking):
    return db.execute(
        "SELECT count(*) FROM bookings WHERE trip_id = ? AND status = 'waiting' "
        "AND id <= ?", (booking["trip_id"], booking["id"])).fetchone()[0]


def places_taken(db, trip_id):
    return sum(size(b) for b in bookings(db, trip_id, "going"))


def free_places(db, trip):
    """Negative when an organiser has cut places below the number going."""
    return trip["places"] - places_taken(db, trip["id"])


def started(trip, now):
    return now >= clock.parse(trip["starts_at"])


def in_last_hours(trip, now, hours):
    return now >= clock.parse(trip["starts_at"]) - timedelta(hours=hours)


def can_take(db, trip, seats):
    """May someone who is not ahead in the queue have `seats` places now?

    Not if anyone waiting could use what is free: they come first, or in the
    late window they have been offered it.
    """
    free = free_places(db, trip)
    return seats <= free and not any(
        size(b) <= free for b in bookings(db, trip["id"], "waiting"))


def reminder_time(trip, config):
    local_start = clock.parse(trip["starts_at"]).astimezone(config.zone)
    day = local_start.date() - timedelta(days=config.reminder_days)
    return datetime.combine(day, time(config.reminder_hour), tzinfo=config.zone)


def settle(db, mailer, config, now, trip_id):
    trip = db.execute("SELECT * FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if trip["cancelled"] or started(trip, now):
        return
    if not in_last_hours(trip, now, config.late_window_hours):
        _move_up(db, mailer, trip)
    elif free_places(db, trip) > trip["seen_free"]:
        _offer(db, mailer, trip)
    db.execute("UPDATE trips SET seen_free = ? WHERE id = ?",
               (max(free_places(db, trip), 0), trip_id))
    _send_reminders(db, mailer, config, now, trip)
    _alert_empty_places(db, mailer, config, now, trip)


def _move_up(db, mailer, trip):
    # In queue order. A pair that does not fit keeps its turn while a single
    # behind them takes the odd place.
    free = free_places(db, trip)
    for booking in bookings(db, trip["id"], "waiting"):
        if size(booking) <= free:
            db.execute("UPDATE bookings SET status = 'going' WHERE id = ?",
                       (booking["id"],))
            free -= size(booking)
            mailer.promoted(booking, trip, booking)


def _offer(db, mailer, trip):
    free = free_places(db, trip)
    for booking in bookings(db, trip["id"], "waiting"):
        if size(booking) <= free:
            mailer.offer(booking, trip)


def _send_reminders(db, mailer, config, now, trip):
    if now < reminder_time(trip, config):
        return
    for booking in bookings(db, trip["id"], "going"):
        added = db.execute(
            "INSERT OR IGNORE INTO reminders (trip_id, member_id, starts_at) "
            "VALUES (?, ?, ?)", (trip["id"], booking["member_id"], trip["starts_at"]))
        if added.rowcount:
            mailer.reminder(booking, trip, booking)


def _alert_empty_places(db, mailer, config, now, trip):
    if trip["empty_alert_sent"] or not in_last_hours(
            trip, now, config.empty_place_alert_hours):
        return
    free = free_places(db, trip)
    if free <= 0:
        return
    addresses = [row["email"] for row in db.execute(
        "SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id "
        "WHERE c.trip_id = ? AND m.active AND m.organiser", (trip["id"],))]
    waiting = len(bookings(db, trip["id"], "waiting"))
    for address in addresses or [config.club_contact]:
        mailer.empty_places(address, trip, free, waiting)
    db.execute("UPDATE trips SET empty_alert_sent = 1 WHERE id = ?", (trip["id"],))


def settle_all(db, mailer, config, now):
    upcoming = db.execute(
        "SELECT id FROM trips WHERE NOT cancelled AND starts_at > ?",
        (clock.stamp(now),)).fetchall()
    for row in upcoming:
        settle(db, mailer, config, now, row["id"])
