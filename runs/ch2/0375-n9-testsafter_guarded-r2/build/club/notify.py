"""Who gets told what: addresses, reply addresses and the values in the text."""

from . import clock
from .db import all_rows, one


def contact_rows(conn, trip_id):
    return all_rows(
        conn,
        "SELECT m.* FROM contacts c JOIN members m ON m.id = c.member_id"
        " WHERE c.trip_id = ? AND m.active = 1 AND m.organiser = 1 ORDER BY m.id",
        trip_id,
    )


def reply_to(app, conn, trip=None):
    if trip is not None:
        emails = [row["email"] for row in contact_rows(conn, trip["id"])]
        if emails:
            return emails
    club = app.settings["club_contact"]
    return [club] if club else []


def trip_values(app, trip):
    zone = app.settings["zone"]
    return {
        "trip_title": trip["title"],
        "starts_at": clock.for_people(clock.parse(trip["starts_at"]), zone),
        "meeting_point": trip["meeting_point"] or "not given",
    }


def member(app, conn, kind, member_id, trip=None, **extra):
    """Email one member, about a trip if given."""
    row = one(conn, "SELECT * FROM members WHERE id = ?", member_id)
    if row is None or not row["active"]:
        return
    values = trip_values(app, trip) if trip else {}
    values.update(extra, name=row["name"])
    app.mailer.queue(conn, kind, row["email"], member_id, values, reply_to(app, conn, trip), trip)


def contacts(app, conn, kind, trip, news="", about=None):
    """Email the trip's contacts. `about` is the member the news concerns."""
    for row in contact_rows(conn, trip["id"]):
        values = trip_values(app, trip)
        values.update(name=row["name"], news=news, member_name=about["name"] if about else "")
        app.mailer.queue(conn, kind, row["email"], row["id"], values,
                         reply_to(app, conn, trip), trip, about["id"] if about else None)
