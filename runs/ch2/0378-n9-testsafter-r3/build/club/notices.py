"""Emails about a trip: who they go to, what goes in them, and where replies go."""
from .clock import parse


def when(club, starts_at):
    """A stored time as the club reads it, e.g. Saturday 1 May 2027 at 09:00."""
    local = parse(starts_at).astimezone(club.config["zone"])
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def contacts(club, trip_id):
    return club.db.all(
        "SELECT m.* FROM contacts c JOIN members m ON m.id = c.member_id "
        "WHERE c.trip_id = ? AND m.active AND m.organiser ORDER BY m.id", trip_id)


def reply_to(club, trip_id):
    return [c["email"] for c in contacts(club, trip_id)] or [club.club_contact()]


def tell(club, kind, trip, member, guest_name=None, **extra):
    """Queue one email to one member about a trip."""
    values = {"name": member["name"], "trip_title": trip["title"],
              "trip_time": when(club, trip["starts_at"]),
              "guest_name": guest_name or "none", **extra}
    club.mail.queue(kind, member["email"], values, reply_to(club, trip["id"]))


def late_dropout(club, trip, dropped, waiting):
    """Tell the trip's contacts, so they can phone round."""
    lines = [f"{n}. {w['name']}, {w['phone'] or 'no phone number'}"
             + (f" (with guest {w['guest_name']})" if w["guest_name"] else "")
             for n, w in enumerate(waiting, 1)]
    values = {"name": "", "trip_title": trip["title"],
              "trip_time": when(club, trip["starts_at"]), "dropped_name": dropped["name"],
              "waiting_list": "\n".join(lines) or "Nobody is waiting."}
    replies = reply_to(club, trip["id"])
    for address in replies:
        club.mail.queue("late_dropout", address, values, replies)
