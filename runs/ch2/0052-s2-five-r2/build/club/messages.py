"""The wording of every email. Change what members read here."""
from .clock import parse


def when(app, starts_at: str) -> str:
    """A trip time as the club reads it, e.g. 'Saturday 1 May 2027 at 09:00'."""
    local = parse(starts_at).astimezone(app.config.tz)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def _send(app, member, kind, subject, *paragraphs):
    body = "\n\n".join([f"Hello {member['name']},", *[p for p in paragraphs if p]])
    app.outbox.queue(member["email"], kind, subject, body + "\n")


def _trip(app, trip) -> str:
    lines = [trip["title"], when(app, trip["starts_at"])]
    if trip["description"]:
        lines.append(trip["description"])
    return "\n".join(lines)


def _guest(booking) -> str:
    return f"Your guest: {booking['guest_name']}" if booking["guest_name"] else ""


def _by(by_organiser) -> str:
    return "An organiser made this change for you." if by_organiser else ""


def login(app, member, token):
    _send(app, member, "login", "Your login link",
          "Use this link to log in. It works for 7 days.",
          f"https://club.example/login?token={token}")


def going(app, member, trip, booking, by_organiser=False):
    _send(app, member, "going", f"You have a place: {trip['title']}",
          "You have a place on this trip.", _trip(app, trip), _guest(booking), _by(by_organiser))


def waiting(app, member, trip, booking, position, by_organiser=False):
    _send(app, member, "waiting", f"Waiting list: {trip['title']}",
          f"You are number {position} on the waiting list for this trip.",
          _trip(app, trip), _guest(booking), _by(by_organiser))


def dropped_out(app, member, trip, by_organiser=False):
    _send(app, member, "dropped_out", f"You have dropped out: {trip['title']}",
          "You are no longer signed up for this trip.", _trip(app, trip), _by(by_organiser))


def promoted(app, member, trip, booking):
    _send(app, member, "promoted", f"A place for you: {trip['title']}",
          "A place came free and you have moved off the waiting list. You are now going.",
          _trip(app, trip), _guest(booking), "If you can no longer come, please drop out.")


def offer(app, member, trip):
    _send(app, member, "offer", f"A place is free: {trip['title']}",
          "A place has come free close to the trip. Everyone waiting has been told, and "
          "the first to accept gets it. Log in and accept if you want it.",
          _trip(app, trip))


def cancelled(app, member, trip):
    _send(app, member, "cancelled", f"Cancelled: {trip['title']}",
          "This trip has been cancelled.", _trip(app, trip))


def rescheduled(app, member, trip, old_starts_at):
    _send(app, member, "rescheduled", f"New time: {trip['title']}",
          f"This trip has moved from {when(app, old_starts_at)}. You keep your place or "
          "your position on the waiting list. If you can no longer come, please drop out.",
          _trip(app, trip))


def reminder(app, member, trip, booking, contact_names):
    contacts = f"Trip contacts: {', '.join(contact_names)}" if contact_names else ""
    _send(app, member, "reminder", f"Reminder: {trip['title']}",
          "This is a reminder that you are going on this trip.",
          _trip(app, trip), _guest(booking), contacts,
          "If you can't come, please drop out so someone else can.")


def empty_place(app, member, trip, free, waiting_count):
    _send(app, member, "empty_place", f"Empty places: {trip['title']}",
          f"Places still empty: {free}. People on the waiting list: {waiting_count}.",
          _trip(app, trip))
