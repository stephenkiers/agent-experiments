"""The emails about trips: who they are from, and what goes into the wording."""
from . import clock, mailer, wording


def when(tx, starts_at):
    """A time as members read it: club time zone, 24-hour clock."""
    local = clock.parse(starts_at).astimezone(tx.settings.timezone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def contacts(tx, trip_id):
    return tx.all("SELECT m.* FROM contacts c JOIN members m ON m.id = c.member_id "
                  "WHERE c.trip_id = ? ORDER BY c.rowid", trip_id)


def reply_to(tx, trip_id):
    addresses = [person["email"] for person in contacts(tx, trip_id)]
    if not addresses and tx.settings.club_contact:
        addresses = [tx.settings.club_contact]
    return addresses


def send(tx, member, kind, trip, **values):
    """Queue one email about a trip to one member."""
    replies = reply_to(tx, trip["id"])
    drop_out = "To drop out, log in to the club's trip pages and choose to drop out of this trip"
    drop_out += f", or email {', '.join(replies)}." if replies else "."
    values["guest_name"] = values.get("guest_name") or "none"
    values.update(name=member["name"], trip_title=trip["title"],
                  trip_time=when(tx, trip["starts_at"]), how_to_drop_out=drop_out)
    subject, body = wording.render(kind, values)
    mailer.queue(tx, member, kind, subject, body, trip_id=trip["id"], reply_to=replies)


def tell_contacts(tx, kind, trip, **values):
    """Email the trip's contacts, or the club contact address if the trip has none."""
    people = contacts(tx, trip["id"])
    if not people and tx.settings.club_contact:
        people = [{"id": None, "email": tx.settings.club_contact, "name": "organiser"}]
    for person in people:
        send(tx, person, kind, trip, **values)
