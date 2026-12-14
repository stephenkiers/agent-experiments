"""Things that happen because the time has come: reminders and empty-place alerts.

`run_due` can be called as often as we like; each thing is recorded as done, so
it is sent once, and anything missed while the server was off is caught up.
"""

from datetime import datetime, time, timedelta

from . import bookings, clock, messages


def reminder_due(config, starts):
    """`reminder_hour` club time, `reminder_days` calendar days before the trip."""
    day = starts.astimezone(config.timezone).date() - timedelta(days=config.reminder_days)
    return datetime.combine(day, time(config.reminder_hour), tzinfo=config.timezone)


def run_due(unit):
    upcoming = unit.all(
        "SELECT * FROM trips WHERE NOT cancelled AND starts_at > ?", clock.stamp(unit.now)
    )
    for trip in upcoming:
        starts = clock.parse(trip["starts_at"])
        if unit.now >= reminder_due(unit.config, starts):
            _send_reminders(unit, trip)
        alert_at = starts - timedelta(hours=unit.config.empty_place_alert_hours)
        if not trip["alert_done"] and unit.now >= alert_at:
            _check_empty_places(unit, trip)


def _send_reminders(unit, trip):
    """Also reaches anyone who got a place after the reminder time."""
    due = unit.all(
        "SELECT b.member_id, b.guest_name, m.name, m.email FROM bookings b "
        "JOIN members m ON m.id = b.member_id "
        "WHERE b.trip_id = ? AND b.status = 'going' AND NOT EXISTS ("
        "  SELECT 1 FROM reminders r WHERE r.trip_id = b.trip_id AND r.member_id = b.member_id)",
        trip["id"],
    )
    for booking in due:
        messages.reminder(unit, booking, trip, booking["guest_name"])
        unit.run(
            "INSERT INTO reminders (trip_id, member_id) VALUES (?, ?)",
            trip["id"], booking["member_id"],
        )


def _check_empty_places(unit, trip):
    """Looked at once per trip, at the set time before it starts."""
    unit.run("UPDATE trips SET alert_done = 1 WHERE id = ?", trip["id"])
    free = bookings.free_places(unit, trip)
    if free <= 0:
        return
    contacts = unit.all(
        "SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id "
        "WHERE c.trip_id = ? AND m.active AND m.organiser",
        trip["id"],
    )
    waiting = len(bookings.in_status(unit, trip["id"], "waiting"))
    for address in [c["email"] for c in contacts] or [unit.config.club_contact]:
        messages.empty_places(unit, address, trip, free, waiting)
