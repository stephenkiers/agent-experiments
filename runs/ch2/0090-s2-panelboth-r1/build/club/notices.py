"""The emails about trips: what they say and who replies go to."""
from . import clock, mail

DROPOUT_INSTRUCTIONS = ("If you can no longer come, please drop out: open the trip where you book "
                        "and choose to drop out, or reply to this email and an organiser will do it.")


def local_time(tx, starts_at):
    moment = clock.parse(starts_at).astimezone(tx.settings.timezone)
    return "%s %d %s at %s" % (moment.strftime("%A"), moment.day, moment.strftime("%B %Y"),
                               moment.strftime("%H:%M"))


def contact_addresses(tx, trip_id):
    """The trip's contacts, or else the club's address."""
    rows = tx.all("SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id"
                  " WHERE c.trip_id = ? AND m.active = 1 ORDER BY m.id", trip_id)
    if rows:
        return [row["email"] for row in rows]
    if tx.settings.club_contact:
        return [tx.settings.club_contact]
    first = tx.one("SELECT email FROM members WHERE organiser = 1 AND active = 1 ORDER BY id")
    return [first["email"]] if first else []


def tell_member(tx, kind, trip, member_id, **extra):
    member = tx.one("SELECT * FROM members WHERE id = ? AND active = 1", member_id)
    if member is None:
        return
    values = {"name": member["name"], "title": trip["title"],
              "starts_at": local_time(tx, trip["starts_at"]),
              "dropout_instructions": DROPOUT_INSTRUCTIONS}
    values.update(extra)
    mail.queue(tx, kind, member["email"], values, member_id=member_id, trip_id=trip["id"],
               reply_to=contact_addresses(tx, trip["id"]),
               expires_at=trip["starts_at"] if kind in ("reminder", "offer") else None)


def tell_contacts(tx, trip, member_id, what_happened):
    """Late changes only, so that organisers can phone people."""
    member = tx.one("SELECT name FROM members WHERE id = ?", member_id)
    addresses = contact_addresses(tx, trip["id"])
    for address in addresses:
        organiser = tx.one("SELECT id, name FROM members WHERE email = ? AND active = 1", address)
        mail.queue(tx, "contact_notice", address,
                   {"name": organiser["name"] if organiser else "there",
                    "member_name": member["name"], "status": what_happened,
                    "title": trip["title"], "starts_at": local_time(tx, trip["starts_at"])},
                   member_id=organiser["id"] if organiser else None, about_id=member_id,
                   trip_id=trip["id"], reply_to=addresses)
