"""Emails about trips: who gets them and what goes into them."""
import datetime as dt
import json

from . import clock, mailer


def reply_to(app, trip_id):
    rows = app.db.all("SELECT m.email FROM trip_contacts c JOIN members m ON m.id = c.member_id "
                      "WHERE c.trip_id = ? AND m.active = 1 ORDER BY m.id", trip_id)
    return [row["email"] for row in rows] or [app.config.contact]


def guest_line(guests):
    return f"\nYour booking includes your guest: {', '.join(guests)}." if guests else ""


def how_to_drop_out(app):
    return (f"If you cannot come, please drop out: log in at {app.config.site_url} and choose "
            "to drop out, or reply to this email and an organiser will do it for you.")


def to_member(app, kind, trip, member_id, guests=(), **values):
    member = app.db.one("SELECT * FROM members WHERE id = ?", member_id)
    if not member["active"]:
        return
    values = {
        "name": member["name"],
        "trip": trip["title"],
        "when": clock.show(clock.parse(trip["starts_at"]), app.config.tz),
        "guest_line": guest_line(list(guests)),
        "note": "",
        "how_to_drop_out": how_to_drop_out(app),
        **values,
    }
    mailer.queue(app, kind, member["email"], values, reply_to=reply_to(app, trip["id"]),
                 trip_id=trip["id"], member_id=member_id)


def late_change(app, trip, member_id, what):
    """Tell the trip's contacts about a change near the trip, so they can phone people."""
    notice = dt.timedelta(hours=app.config.organiser_notice_hours)
    if app.clock.now() < clock.parse(trip["starts_at"]) - notice:
        return
    member = app.db.one("SELECT * FROM members WHERE id = ?", member_id)
    addresses = reply_to(app, trip["id"])
    for address in addresses:
        contact = app.db.one("SELECT * FROM members WHERE email = ?", address)
        mailer.queue(app, "organiser_notice", address, {
            "name": contact["name"] if contact else "organiser",
            "member_name": member["name"],
            "member_phone": member["phone"] or "not recorded",
            "what": what,
            "trip": trip["title"],
            "when": clock.show(clock.parse(trip["starts_at"]), app.config.tz),
        }, reply_to=addresses, trip_id=trip["id"],
            member_id=contact["id"] if contact else None, about_id=member_id)


def reminder_due_at(app, starts_at):
    day = starts_at.astimezone(app.config.tz).date() - dt.timedelta(days=app.config.reminder_days)
    return dt.datetime.combine(day, dt.time(app.config.reminder_hour), app.config.tz)


def queue_due_reminders(app):
    """Remind everyone with a place who is due a reminder and has not had one.

    Covers the timed send, late sign-ups and promotions, and anything missed
    while the server was off. Recording it in the same transaction as queuing
    the mail is what makes it happen exactly once.
    """
    now = app.clock.now()
    for trip in app.db.all("SELECT * FROM trips WHERE cancelled = 0 AND starts_at > ?",
                           clock.iso(now)):
        if now < reminder_due_at(app, clock.parse(trip["starts_at"])):
            continue
        rows = app.db.all(
            "SELECT b.* FROM bookings b JOIN members m ON m.id = b.member_id "
            "WHERE b.trip_id = ? AND b.status = 'going' AND m.active = 1 AND NOT EXISTS "
            "(SELECT 1 FROM reminders r WHERE r.trip_id = b.trip_id "
            "AND r.member_id = b.member_id) ORDER BY b.id", trip["id"])
        for row in rows:
            app.db.insert("reminders", trip_id=trip["id"], member_id=row["member_id"],
                          sent_at=clock.iso(now))
            to_member(app, "reminder", trip, row["member_id"], json.loads(row["guests"]))
