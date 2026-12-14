"""Things that happen because of the time: offers, reminders and empty-place alerts."""

from . import clock as times
from . import places


def refresh(service, trip_id, now, acting=None):
    """Do everything now due for one trip."""
    trip = service.db.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if not places.is_open(trip, now):
        return
    places.settle(service, trip, now, acting)
    _send_reminders(service, trip, now)
    _alert_empty_places(service, trip, now)


def run_due(service, now):
    for row in service.db.all(
            "SELECT id FROM trips WHERE cancelled = 0 AND starts_at > ? ORDER BY id", now):
        refresh(service, row["id"], now)


def reminder_time(service, starts_at):
    config = service.config
    return times.days_before_at_hour(
        starts_at, config.reminder_days, config.reminder_hour, config.zone)


def _send_reminders(service, trip, now):
    """Once per person per trip, to those with a place; at once if they get one late."""
    if now < reminder_time(service, trip["starts_at"]):
        return
    due = service.db.all(
        "SELECT m.* FROM bookings b JOIN members m ON m.id = b.member_id "
        "WHERE b.trip_id = ? AND b.status = 'going' AND m.active = 1 AND NOT EXISTS "
        "(SELECT 1 FROM reminders r WHERE r.trip_id = b.trip_id AND r.member_id = m.id) "
        "ORDER BY b.id", trip["id"])
    for member in due:
        service.queue_mail("reminder", member, now, trip)
        service.db.run("INSERT INTO reminders (trip_id, member_id) VALUES (?, ?)",
                       trip["id"], member["id"])


def _alert_empty_places(service, trip, now):
    """Tell the organisers, once, about a place still empty shortly before the start."""
    if trip["alerted"] or now < trip["starts_at"] - service.config.empty_place_alert_hours * 3600:
        return
    free = places.free_places(service.db, trip)
    if free <= 0:
        return
    for recipient in service.trip_contacts(trip["id"]) or [service.club_contact]:
        service.queue_mail("empty_place", recipient, now, trip, free=str(free))
    service.db.run("UPDATE trips SET alerted = 1 WHERE id = ?", trip["id"])
