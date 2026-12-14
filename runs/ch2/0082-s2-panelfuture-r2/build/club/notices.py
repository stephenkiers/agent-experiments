"""Emails about trips: to the member concerned, or to the trip's contacts."""
from . import mail


def contacts(conn, trip_id):
    return conn.execute(
        "SELECT members.* FROM trip_contacts c JOIN members ON members.id = c.member_id "
        "WHERE c.trip_id = ? AND members.active AND members.organiser ORDER BY members.id",
        (trip_id,)).fetchall()


def reply_addresses(app, conn, trip_id):
    """The trip's contacts; failing that the club address; failing that an organiser."""
    addresses = [row["email"] for row in contacts(conn, trip_id)]
    if addresses:
        return addresses
    if app.settings.club_contact:
        return [app.settings.club_contact]
    first = conn.execute(
        "SELECT email FROM members WHERE organiser AND active ORDER BY email_key != "
        "(SELECT value FROM meta WHERE key = 'organiser_email'), id LIMIT 1").fetchone()
    return [first["email"]] if first else []


def party(guests):
    """Who a booking is for, as words that follow "a place for"."""
    if not guests:
        return "you"
    return "you and your guest " + " and ".join(guests)


def _fields(app, trip, name, guests, who, extra):
    return dict({"name": name, "club": app.settings.club_name, "site": app.settings.site_url,
                 "trip": trip["title"], "when": app.settings.friendly(trip["starts_at"]),
                 "who": who, "party": party(guests)}, **extra)


def tell_member(app, conn, kind, trip, member, guests=(), actor=None, **extra):
    who = "an organiser" if actor and actor["id"] != member["id"] else "you"
    mail.queue(app, conn, kind, member["email"],
               _fields(app, trip, member["name"], guests, who, extra),
               reply_to=reply_addresses(app, conn, trip["id"]),
               member_id=member["id"], trip=trip)


def tell_contacts(app, conn, kind, trip, **extra):
    reply_to = reply_addresses(app, conn, trip["id"])
    people = [(row["email"], row["name"], row["id"]) for row in contacts(conn, trip["id"])]
    if not people:  # someone still needs to hear about it
        people = [(address, "organiser", None) for address in reply_to]
    for address, name, member_id in people:
        mail.queue(app, conn, kind, address, _fields(app, trip, name, (), "", extra),
                   reply_to=reply_to, member_id=member_id, trip=trip)
