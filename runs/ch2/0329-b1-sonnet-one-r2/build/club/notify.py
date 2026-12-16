"""Writing the emails about trips."""
from . import clock, members

DROPOUT = ("If you can't come, sign in and drop out of the trip so someone else can have the "
           "place, or reply to this email and an organiser will do it for you.")
EXPIRES_AT_START = ("reminder", "offer")


def when(app, starts_at):
    """'Saturday 1 May 2027, 09:00' in club time."""
    local = clock.parse(starts_at).astimezone(app.settings.timezone)
    return f"{local:%A} {local.day} {local:%B %Y, %H:%M}"


def contacts(app, trip_id):
    return app.db.all(
        "SELECT members.* FROM contacts JOIN members ON members.id = member_id"
        " WHERE trip_id = ? AND active = 1 ORDER BY members.id", trip_id)


def club_contact(app):
    """The configured address, else the first organiser's."""
    if app.settings.club_contact:
        return app.settings.club_contact
    row = app.db.one(
        "SELECT email FROM members WHERE active = 1 AND (organiser = 1 OR id = "
        " (SELECT value FROM meta WHERE key = 'first_organiser_id'))"
        " ORDER BY id != (SELECT value FROM meta WHERE key = 'first_organiser_id'), id")
    return row["email"] if row else app.settings.organiser_email


def reply_to(app, trip_id):
    return [c["email"] for c in contacts(app, trip_id)] or [club_contact(app)]


def _send(app, kind, trip, to, member_id, values):
    subject, body = app.wording.render(kind, {
        "title": trip["title"], "starts_at": when(app, trip["starts_at"]),
        "dropout_instructions": DROPOUT, **values})
    app.mail.queue(kind, to, subject, body, reply_to=reply_to(app, trip["id"]),
                   trip_id=trip["id"], member_id=member_id,
                   expires_at=trip["starts_at"] if kind in EXPIRES_AT_START else None)


def member(app, kind, trip, member_id, *, status=None, position=None, guest_name=None):
    """Email one member about their place on a trip."""
    person = members.get(app, member_id)
    if not person["active"]:
        return
    if status is None:      # describe their booking as it is now
        booking = app.db.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                             trip["id"], member_id)
        status, guest_name = "not booked", None
        if booking:
            guest_name = booking["guest_name"]
            status = "going" if booking["status"] == "going" else "on the waiting list"
            if guest_name:
                status += f" (with your guest {guest_name})"
    _send(app, kind, trip, person["email"], member_id, {
        "name": person["name"], "status": status, "guest_name": guest_name or "",
        "position": "" if position is None else str(position)})


def organisers(app, trip, member_id, happened):
    """Tell the trip's contacts about a late change, e.g. 'dropped out of'."""
    subject_name = members.display_name(members.get(app, member_id))
    recipients = [(c["email"], c["name"]) for c in contacts(app, trip["id"])]
    for address, name in recipients or [(club_contact(app), "there")]:
        _send(app, "contact_notice", trip, address, member_id,
              {"name": name, "member_name": subject_name, "status": happened})
