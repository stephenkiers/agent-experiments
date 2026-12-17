"""Turns "tell this member about this trip" into a queued mail."""

from .clock import in_words


def contact_people(app, trip_id):
    """The organisers listed as contacts for a trip."""
    return app.store.all(
        "SELECT m.* FROM contacts c JOIN members m ON m.id = c.member_id"
        " WHERE c.trip_id = ? AND m.active AND m.organiser ORDER BY m.id",
        trip_id,
    )


def _queue(app, kind, recipient, name, contacts, now, values):
    reply_to = [c["email"] for c in contacts] or [app.config.club_contact]
    signature = " and ".join(c["name"] for c in contacts) or f"the {app.config.club_name}"
    values = {"club_name": app.config.club_name, "name": name, "contacts": signature, **values}
    app.mail.queue(kind, recipient, reply_to, now, values)


def tell_about_trip(app, kind, member, trip, now, **values):
    values = {"trip": trip["title"], "when": in_words(trip["starts_at"], app.config.zone), **values}
    _queue(app, kind, member["email"], member["name"],
           contact_people(app, trip["id"]), now, values)


def tell_contacts(app, kind, trip, now, **values):
    """Mail the trip's contacts, or the club contact if there are none."""
    contacts = contact_people(app, trip["id"])
    values = {"trip": trip["title"], "when": in_words(trip["starts_at"], app.config.zone), **values}
    recipients = [(c["email"], c["name"]) for c in contacts]
    for email, name in recipients or [(app.config.club_contact, "organiser")]:
        _queue(app, kind, email, name, contacts, now, values)


def send_login_link(app, member, token, now):
    link = f"https://club.example/login?token={token}"
    _queue(app, "login", member["email"], member["name"], [], now, {"link": link})
