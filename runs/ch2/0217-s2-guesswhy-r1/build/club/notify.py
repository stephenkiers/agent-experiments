"""Who is emailed about what. The wording lives in templates/; this only picks recipients
and fills in the variables. Mail never names other members or gives phone numbers, except
the notices to a trip's organisers (which name the member, never the phone number)."""
from . import mail
from .model import trip_start
from .timeutil import human_time


def contact_addresses(ctx, trip):
    """Addresses of the trip's contacts, or the club contact if none are left."""
    members = [ctx.state["members"][str(i)] for i in trip["contacts"]
               if str(i) in ctx.state["members"]]
    addresses = [m["email"] for m in members if m["active"] and m["organiser"]]
    if not addresses and ctx.config.club_contact:
        addresses = [ctx.config.club_contact]
    return addresses


def when(ctx, trip):
    return human_time(trip_start(trip), ctx.config.zone)


def by_line(actor, on_behalf):
    return f"{actor['name']}, an organiser, did this for you.\n\n" if on_behalf and actor else ""


def to_member(ctx, kind, member, trip, **extra):
    variables = {"name": member["name"], "title": trip["title"], "when": when(ctx, trip)}
    variables.update(extra)
    mail.enqueue(ctx, member["email"], kind, variables, reply_to=contact_addresses(ctx, trip))


def to_contacts(ctx, trip, kind, **extra):
    for address in contact_addresses(ctx, trip):
        contact = next((m for m in ctx.state["members"].values() if m["email"] == address), None)
        variables = {"name": contact["name"] if contact else "organiser",
                     "title": trip["title"], "when": when(ctx, trip)}
        variables.update(extra)
        mail.enqueue(ctx, address, kind, variables, reply_to=contact_addresses(ctx, trip))


def to_everyone_signed_up(ctx, trip, kind, **extra):
    """Everyone going or waiting (and active)."""
    for entry in trip["signups"]:
        member = ctx.state["members"].get(str(entry["member_id"]))
        if member and member["active"]:
            to_member(ctx, kind, member, trip, **extra)
