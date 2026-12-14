"""Turns something that happened into an email to one person."""
from . import clock, mail, wording


def club_contact(ctx):
    if ctx.config["club_contact"]:
        return ctx.config["club_contact"]
    row = ctx.one(
        "SELECT email FROM members WHERE active AND organiser"
        " ORDER BY id != (SELECT value FROM meta WHERE key = 'first_organiser'), id"
    )
    return row["email"]


def contacts(ctx, trip_id):
    return ctx.all(
        "SELECT m.* FROM trip_contacts c JOIN members m ON m.id = c.member_id"
        " WHERE c.trip_id = ? ORDER BY m.id", trip_id,
    )


def send(ctx, kind, member, *, trip=None, about_id=None, expires_at=None, to=None, **fields):
    """Queue one mail. `member` is the recipient's row (None only when `to` is given)."""
    zone = ctx.config["zone"]
    fields.setdefault("name", member["name"] if member else "there")
    fields.setdefault("email", member["email"] if member else to)
    if trip is not None:
        fields.setdefault("title", trip["title"])
        fields.setdefault("when", clock.describe(trip["starts_at"], zone))
        reply_to = [c["email"] for c in contacts(ctx, trip["id"])] or [club_contact(ctx)]
    else:
        reply_to = [club_contact(ctx)]
    for optional in ("guest_line", "by_line", "free_line", "reason_line"):
        fields.setdefault(optional, "")
    subject, body = wording.render(ctx.templates_dir, kind, fields)
    mail.enqueue(
        ctx, kind,
        {"to": to or member["email"], "subject": subject, "body": body, "kind": kind,
         "reply_to": reply_to},
        member_id=member["id"] if member else None, about_id=about_id,
        trip_id=trip["id"] if trip is not None else None, expires_at=expires_at,
    )


def send_to_contacts(ctx, kind, trip, **options):
    """To the trip's organiser contacts, or the club address if it has none."""
    people = contacts(ctx, trip["id"])
    if people:
        for person in people:
            send(ctx, kind, person, trip=trip, **options)
    else:
        send(ctx, kind, None, to=club_contact(ctx), trip=trip, **options)
