"""The emails about a trip."""
from . import clock, mail


def reply_addresses(ctx, trip_id):
    """The trip's contacts, or the club's shared address if it has none."""
    rows = ctx.all(
        "SELECT email FROM members JOIN trip_contacts ON member_id = members.id"
        " WHERE trip_id = ? AND active = 1 ORDER BY members.id", trip_id)
    if rows:
        return [row["email"] for row in rows]
    if ctx.settings["club_contact"]:
        return [ctx.settings["club_contact"]]
    # No club_contact set yet: any organiser is better than a reply going nowhere.
    rows = ctx.all("SELECT email FROM members WHERE organiser = 1 AND active = 1 ORDER BY id")
    return [rows[0]["email"]] if rows else []


def send(ctx, kind, member, trip, expires=False, **values):
    starts = clock.parse(trip["starts_at"])
    values = {
        "title": trip["title"],
        "when": ctx.settings.describe(starts),
        "details": trip["description"],
        "login_url": ctx.settings["login_url"],
        **values,
    }
    mail.queue(ctx, kind, member, values, trip_id=trip["id"],
               reply_to=reply_addresses(ctx, trip["id"]),
               expires_at=trip["starts_at"] if expires else None)


def tell_contacts(ctx, actor, trip, news):
    """News that may need a phone call to someone."""
    contacts = ctx.all(
        "SELECT members.* FROM members JOIN trip_contacts ON member_id = members.id"
        " WHERE trip_id = ? AND active = 1", trip["id"])
    if not contacts and ctx.settings["club_contact"]:
        contacts = [{"id": None, "name": "organiser", "email": ctx.settings["club_contact"]}]
    for contact in contacts:
        if not actor or contact["id"] != actor["id"]:
            send(ctx, "organiser_notice", contact, trip, expires=True, news=news)
