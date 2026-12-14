"""The wording of every email.

TEMPLATES holds the standard subject and opening text of each message; the club
can replace either in config.json. Facts such as times, links and lists are
added after the text, so a change of wording cannot lose them.
"""
import secrets
import time

from . import clock

PLACEHOLDERS = ("name", "title", "club_name")

# name of the message: (kind, subject, text)
TEMPLATES = {
    "login": ("login", "Your login link",
              "Use this link to log in. It works for 7 days."),
    "welcome": ("welcome", "Welcome to {club_name}",
                "You have been added as a member, so you can now sign up for trips."),
    "signed_up": ("signup", "You're going: {title}", "You have a place."),
    "waiting": ("waiting", "Waiting list: {title}", "You are on the waiting list."),
    "dropped_out": ("dropout", "You've dropped out: {title}",
                    "You are no longer signed up for {title}."),
    "taken_off": ("dropout", "Taken off: {title}",
                  "An organiser has taken you off {title}."),
    "promoted": ("promoted", "You now have a place: {title}",
                 "A place has come free and it is yours. If you can no longer come, "
                 "please drop out so someone else can."),
    "offer": ("offer", "A place is free: {title}",
              "A place has come free. It is not yours yet: everyone waiting has been "
              "told, and the first to accept it gets it."),
    "changed": ("change", "Changes to {title}", "There is news about {title}."),
    "message": ("message", "About {title}", "A message from the organisers about {title}."),
    "cancelled": ("cancelled", "Cancelled: {title}", "{title} has been cancelled."),
    "reminder": ("reminder", "Reminder: {title}",
                 "You have a place. If you can no longer come, please drop out."),
    "no_place": ("no-place", "No place yet: {title}",
                 "You are still on the waiting list and do not have a place, so please "
                 "do not turn up unless you are told you have one."),
    "roster": ("roster", "Who's coming: {title}", "Here is the list for {title}."),
    "late_change": ("late-change", "Late change: {title}",
                    "Who is coming on {title} has changed close to the start."),
    "email_changed": ("account", "Your login email has changed",
                      "This is now the email address you log in with. Please ask for a "
                      "new login link."),
    "role_gained": ("role", "You are now an organiser",
                    "You have been made an organiser of {club_name}."),
    "role_lost": ("role", "You are no longer an organiser",
                  "Your organiser access to {club_name} has been removed."),
    "organisers_changed": ("organiser-change", "Change of organisers",
                           "The list of organisers has changed."),
    "removed": ("removed", "Your club membership has ended",
                "You have been removed from the club's member list, and from any upcoming "
                "trips. Please contact an organiser if this is a mistake."),
}


def send(ctx, member, template, *facts, title=""):
    """Queue one email. `facts` are paragraphs to follow the standard text."""
    kind, subject, text = TEMPLATES[template]
    own = ctx.settings.wording.get(template, {})
    values = {"name": member["name"], "title": title, "club_name": ctx.settings.club_name}
    signature = ctx.settings.club_name
    if ctx.settings.club_contact:
        signature += "\n" + ctx.settings.club_contact
    paragraphs = [
        f"Hello {member['name']},",
        own.get("text", text).format(**values),
        *[fact for fact in facts if fact],
        signature,
    ]
    ctx.db.execute(
        "INSERT INTO mail_queue (recipient, subject, body, kind, file) VALUES (?, ?, ?, ?, ?)",
        (
            member["email"],
            own.get("subject", subject).format(**values),
            "\n\n".join(paragraphs) + "\n",
            kind,
            # Sorts by age, and stays unique even after a restore from backup.
            f"{time.time_ns():020d}-{secrets.token_hex(4)}",
        ),
    )


def trip_facts(ctx, trip):
    """When, where and the rest, as written in every email about a trip."""
    lines = [
        f"Trip: {trip['title']}",
        f"Starts: {clock.to_words(trip['starts_at'], ctx.settings.zone)}",
    ]
    lines += [f"{label}: {trip[name]}" for name, label in DETAIL_LABELS.items() if trip[name]]
    if ctx.settings.trip_url:
        lines.append(ctx.settings.trip_url.replace("{id}", str(trip["id"])))
    return "\n".join(lines)


def about_trip(ctx, member, template, trip, *facts):
    send(ctx, member, template, *facts, trip_facts(ctx, trip), title=trip["title"])


DETAIL_LABELS = {
    "meeting_point": "Meeting point",
    "distance": "Distance",
    "difficulty": "Difficulty",
    "cost": "Cost",
    "what_to_bring": "What to bring",
    "description": "Details",
}
