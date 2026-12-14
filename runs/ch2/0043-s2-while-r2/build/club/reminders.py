"""The timed work: one reminder to each person with a place."""

from . import emails


def send_due(tx):
    """Also covers people who get a place after the reminder time: they are due at once."""
    unreminded = tx.all(
        "SELECT b.id AS booking_id, b.guest_name, b.trip_id, m.name, m.email "
        "FROM bookings b JOIN trips t ON t.id = b.trip_id JOIN members m ON m.id = b.member_id "
        "WHERE b.status = 'going' AND m.active AND NOT t.cancelled AND t.starts_at > ? "
        "AND b.reminded_for IS NOT t.starts_at",
        tx.now,
    )
    for row in unreminded:
        trip = tx.one("SELECT * FROM trips WHERE id = ?", row["trip_id"])
        if tx.now >= tx.config.reminder_due(trip["starts_at"]):
            emails.reminder(tx, row, trip, row["guest_name"])
            tx.run("UPDATE bookings SET reminded_for = ? WHERE id = ?",
                   trip["starts_at"], row["booking_id"])
