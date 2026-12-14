"""The wording of every email the service sends."""

from . import mail
from .settings import parse_time

SITE = "https://club.example"


def _send(ctx, to, subject, paragraphs, kind, reply_to=None):
    body = "\n\n".join(p for p in paragraphs if p) + f"\n\n{ctx.settings.club_name}\n"
    mail.queue(ctx, to, subject, body, kind, reply_to)


def login_link(ctx, member, token, days):
    _send(ctx, member["email"], f"Your {ctx.settings.club_name} login link", [
        f"Hello {member['name']},",
        f"Use this link to log in:\n{SITE}/login?token={token}",
        f"It works for {days} days.",
    ], "login")


def _about_trip(ctx, member, trip, subject, message, kind, extra=()):
    """An email to one member about one trip; replies go to the trip's contacts."""
    contacts = ctx.all(
        "SELECT m.name, m.email FROM trip_contacts c JOIN members m ON m.id = c.member_id"
        " WHERE c.trip_id = ? AND m.active ORDER BY m.name, m.id", trip["id"])
    if contacts:
        names = " and ".join(c["name"] for c in contacts)
        reply_line = f"Questions? Reply to this email to reach {names}."
    else:
        reply_line = "Questions? Reply to this email to reach the club."
    when = ctx.settings.local(parse_time(trip["starts_at"]))
    _send(ctx, member["email"], f"{subject}: {trip['title']}", [
        f"Hello {member['name']},",
        message,
        f"{trip['title']}\n{when}",
        *extra,
        reply_line,
    ], kind, [c["email"] for c in contacts] or None)


def _with_guest(guest_name):
    return f" with your guest {guest_name}" if guest_name else ""


def has_place(ctx, member, trip, guest_name):
    _about_trip(ctx, member, trip, "You have a place",
                f"You have a place on this trip{_with_guest(guest_name)}.", "place")


def waiting(ctx, member, trip, guest_name, position):
    _about_trip(ctx, member, trip, "You are on the waiting list",
                f"You are number {position} on the waiting list{_with_guest(guest_name)}.",
                "waiting")


def place_offered(ctx, member, trip, free, needed):
    if needed > free:
        message = (f"A place has come free, but you and your guest need {needed} and "
                   f"{free} is free at the moment. You stay on the waiting list.")
    else:
        message = ("A place has come free. The first person on the waiting list to accept "
                   f"gets it. To accept, log in at {SITE}/login and accept the place "
                   "before the trip starts.")
    _about_trip(ctx, member, trip, "A place has come free", message, "offer")


def dropped_out(ctx, member, trip):
    _about_trip(ctx, member, trip, "You are off the trip",
                "You are no longer signed up or waiting for this trip.", "dropout")


def guest_changed(ctx, member, trip, guest_name):
    message = (f"Your booking now includes your guest {guest_name}." if guest_name
               else "Your guest has been taken off your booking. You keep your own.")
    _about_trip(ctx, member, trip, "Your guest", message, "guest")


def late_dropout(ctx, contact, trip, who, what):
    _about_trip(ctx, contact, trip, "Late drop-out",
                f"{who} {what} close to the start of this trip.", "late-dropout")


def trip_changed(ctx, member, trip, old_title, old_starts_at):
    changes = []
    if old_title != trip["title"]:
        changes.append(f"It was called {old_title}.")
    if old_starts_at != trip["starts_at"]:
        changes.append(f"It was due to start on {ctx.settings.local(parse_time(old_starts_at))}.")
    _about_trip(ctx, member, trip, "Trip changed",
                "This trip has changed. You keep your place or your spot on the waiting "
                "list.\n" + "\n".join(changes), "trip-changed")


def cancelled(ctx, member, trip):
    _about_trip(ctx, member, trip, "Trip cancelled",
                "Sorry, this trip has been cancelled.", "cancelled")


def reminder(ctx, member, trip, guest_name):
    _about_trip(ctx, member, trip, "Reminder",
                f"A reminder that you have a place on this trip{_with_guest(guest_name)}.",
                "reminder", extra=[
                    trip["details"],
                    f"Can't come? Log in at {SITE}/login and drop out of this trip, so that "
                    "someone else can have the place. Or reply to this email.",
                ])
