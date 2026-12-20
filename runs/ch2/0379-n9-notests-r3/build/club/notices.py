"""Who gets told what, and the history organisers can check."""

from datetime import datetime


def club_contact(app):
    if app.settings.club_contact:
        return app.settings.club_contact
    return app.db.one("SELECT email FROM members ORDER BY id LIMIT 1")["email"]


def contacts_of(app, trip_id):
    return app.db.all(
        "SELECT m.* FROM trip_contacts c JOIN members m ON m.id = c.member_id"
        " WHERE c.trip_id = ? ORDER BY m.id", trip_id)


def local_time(app, seconds):
    moment = datetime.fromtimestamp(seconds, app.settings.zone)
    return f"{moment:%A} {moment.day} {moment:%B %Y} at {moment:%H:%M}"


def tell_member(app, kind, member, **values):
    """Mail that is not about a trip."""
    app.mail.queue(kind, member["email"], {"name": member["name"], **values}, [club_contact(app)])


def tell_about_trip(app, kind, trip, recipient, name, **values):
    reply_to = [row["email"] for row in contacts_of(app, trip["id"])] or [club_contact(app)]
    values = {"name": name, "trip_title": trip["title"],
              "trip_time": local_time(app, trip["starts_at"]), **values}
    app.mail.queue(kind, recipient, values, reply_to, trip["id"])


def record(app, action, by=None, member=None, trip_id=None):
    """Add to the history. `by` is None for things the service does by itself."""
    app.db.run(
        "INSERT INTO log (at, by_email, action, member_email, trip_id) VALUES (?, ?, ?, ?, ?)",
        app.clock.now(), by and by["email"], action, member and member["email"], trip_id)
