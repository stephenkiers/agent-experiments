"""Emails about trips: who gets them and what the templates can say."""

import json

from . import clock


def reply_to(app, tx, trip_id):
    """The trip's contacts, or the club address if there are none."""
    rows = tx.execute(
        "SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id"
        " WHERE c.trip_id = ? AND m.active = 1 AND m.organiser = 1 ORDER BY m.id",
        (trip_id,),
    ).fetchall()
    return [row["email"] for row in rows] or [app.config["club_contact"]]


def _values(app, trip, **extra):
    return {"trip": trip["title"],
            "when": app.config.local_time(clock.parse(trip["starts_at"])),
            "details": trip["description"],
            "late_hours": app.config["late_window_hours"],
            "by": "", "guest_line": "", "reason_line": "", "news": "", **extra}


def to_booking(app, tx, kind, trip, member_id, **extra):
    """Email one member about their booking on a trip."""
    row = tx.execute(
        "SELECT m.name, m.email, b.guests FROM members m LEFT JOIN bookings b"
        " ON b.member_id = m.id AND b.trip_id = ? WHERE m.id = ?",
        (trip["id"], member_id),
    ).fetchone()
    guests = json.loads(row["guests"] or "[]")
    if guests:
        extra["guest_line"] = f"Your guest: {', '.join(guests)}\n"
    app.mailer.queue(
        tx, kind, row["email"], _values(app, trip, name=row["name"], **extra),
        reply_to=reply_to(app, tx, trip["id"]),
        expires_at=clock.parse(trip["starts_at"]) if kind in ("reminder", "offer") else None,
        trip_id=trip["id"],
    )


def to_contacts(app, tx, trip, news):
    """Tell the organisers about something that may need a phone call."""
    addresses = reply_to(app, tx, trip["id"])
    for address in addresses:
        app.mailer.queue(tx, "organiser_alert", address, _values(app, trip, news=news),
                         reply_to=addresses, trip_id=trip["id"])
