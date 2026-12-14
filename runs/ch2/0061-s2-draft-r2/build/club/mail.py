"""The wording of every email the service sends."""
import json

LOGIN_URL = "https://club.example/login?token="


def send(ctx, to, kind, subject, body):
    message = {"to": to, "subject": subject, "body": body, "kind": kind}
    ctx.run("INSERT INTO outbox (message) VALUES (?)", json.dumps(message))


def when(ctx, moment):
    local = moment.astimezone(ctx.config.timezone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def login_link(ctx, member, token):
    send(ctx, member["email"], "login", "Your login link",
         f"Hello {member['name']},\n\nUse this link to log in:\n{LOGIN_URL}{token}\n\n"
         "It works for 7 days.")


def _to_member(ctx, member, trip, kind, subject, text):
    send(ctx, member["email"], kind, f"{subject}: {trip.title}",
         f"Hello {member['name']},\n\n{text}\n\n{trip.title}\n{when(ctx, trip.starts_at)}")


def _with_guest(guest):
    return f" Your guest {guest} is included." if guest else ""


def _by(organiser):
    return "An organiser made this change for you. " if organiser else ""


def got_place(ctx, member, trip, guest, organiser=False):
    _to_member(ctx, member, trip, "place", "You have a place",
               f"{_by(organiser)}You have a place on this trip.{_with_guest(guest)}")


def on_waiting_list(ctx, member, trip, guest, position, organiser=False):
    _to_member(ctx, member, trip, "waiting", "You're on the waiting list",
               f"{_by(organiser)}You are number {position} on the waiting list."
               f"{_with_guest(guest)}")


def guest_changed(ctx, member, trip, guest, organiser=False):
    text = f"Your guest is now {guest}." if guest else "Your guest has been removed."
    _to_member(ctx, member, trip, "guest", "Your guest has changed", _by(organiser) + text)


def dropped_out(ctx, member, trip, guest, organiser=False):
    also = f" Your guest {guest} has been taken off too." if guest else ""
    _to_member(ctx, member, trip, "dropout", "You've dropped out",
               f"{_by(organiser)}You are no longer signed up for this trip.{also}")


def offer(ctx, member, trip, guest, free):
    text = (f"A place is free ({free} in total). It goes to whoever accepts first, "
            "so accept it in the club app if you can come.")
    if guest and free < 2:
        text += (" You have a guest, so you need two places. To take one place, "
                 "remove your guest first.")
    _to_member(ctx, member, trip, "offer", "A place is free", text)


def changed(ctx, member, trip, old_title, old_starts_at):
    lines = ["This trip has changed."]
    if old_title != trip.title:
        lines.append(f"It was called: {old_title}")
    if old_starts_at != trip.starts_at:
        lines.append(f"It was due to start on {when(ctx, old_starts_at)}.")
    lines.append("The details are now:")
    _to_member(ctx, member, trip, "changed", "Trip changed", "\n".join(lines))


def cancelled(ctx, member, trip):
    _to_member(ctx, member, trip, "cancelled", "Trip cancelled",
               "Sorry, this trip has been cancelled.")


def reminder(ctx, member, trip, guest):
    _to_member(ctx, member, trip, "reminder", "Reminder",
               f"This is a reminder that you are going on this trip.{_with_guest(guest)}")


def late_dropout(ctx, address, trip, description):
    send(ctx, address, "late_dropout", f"Late drop-out: {trip.title}",
         f"{description}\n\n{trip.title}\n{when(ctx, trip.starts_at)}\n"
         f"Places taken: {trip.taken} of {trip.places}")


def empty_place(ctx, address, trip):
    send(ctx, address, "empty_place", f"Empty places: {trip.title}",
         f"{trip.free} place(s) still empty on this trip.\n\n{trip.title}\n"
         f"{when(ctx, trip.starts_at)}\nPlaces taken: {trip.taken} of {trip.places}\n"
         f"People or pairs waiting: {len(trip.waiting)}")
