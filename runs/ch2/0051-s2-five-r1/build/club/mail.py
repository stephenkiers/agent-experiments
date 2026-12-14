"""The wording of every email, and the queue they go into."""

from .config import parse_time

LOGIN_LINK = "https://club.example/login?token="


def short_name(name):
    """'Mary Jane O'Brien' -> 'Mary O.', the most an ordinary member sees of another."""
    words = name.split()
    if len(words) < 2:
        return name
    return f"{words[0]} {words[-1][0].upper()}."


def when(ctx, starts_at):
    """A stored UTC time as people in the club read it, e.g. 'Saturday 1 May 2027 at 09:00'."""
    local = parse_time(starts_at).astimezone(ctx.config.zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def _queue(ctx, to, subject, body, kind):
    ctx.run(
        "INSERT INTO emails (recipient, subject, body, kind) VALUES (?, ?, ?, ?)",
        to, subject, body, kind,
    )


def _send(ctx, member, subject, text, kind):
    _queue(ctx, member["email"], subject, f"Hello {member['name']},\n\n{text}\n", kind)


def _trip_lines(ctx, trip):
    lines = f"{trip['title']}\n{when(ctx, trip['starts_at'])}"
    if trip["description"]:
        lines += f"\n\n{trip['description']}"
    return lines


def login(ctx, member, token):
    _send(
        ctx, member, "Your login link",
        f"Use this link to log in. It works for 7 days.\n\n{LOGIN_LINK}{token}",
        "login",
    )


def reminder(ctx, member, trip, guest_name, contact_names):
    text = f"A reminder that you have a place on this trip:\n\n{_trip_lines(ctx, trip)}"
    if guest_name:
        text += f"\n\nYour guest: {guest_name}"
    if contact_names:
        text += f"\n\nTrip contacts: {', '.join(contact_names)}"
    text += "\n\nIf you can no longer come, please drop out so someone else can."
    _send(ctx, member, f"Reminder: {trip['title']}", text, "reminder")


def booked_for_you(ctx, member, trip, status, guest_name, position):
    """An organiser made or changed a booking on the member's behalf."""
    if status == "going":
        state = "You have a place"
    else:
        state = f"You are on the waiting list, at position {position}"
    guest = f" with your guest {guest_name}" if guest_name else ""
    _send(
        ctx, member, f"Your booking: {trip['title']}",
        f"An organiser has updated your booking. {state}{guest}.\n\n{_trip_lines(ctx, trip)}",
        "signed_up",
    )


def dropped_for_you(ctx, member, trip):
    _send(
        ctx, member, f"You have been taken off: {trip['title']}",
        f"An organiser has dropped you out of this trip.\n\n{_trip_lines(ctx, trip)}",
        "dropped_out",
    )


def promoted(ctx, member, trip, guest_name):
    guest = f" for you and your guest {guest_name}" if guest_name else ""
    _send(
        ctx, member, f"You have a place: {trip['title']}",
        f"A place has come free and you have moved off the waiting list{guest}. "
        f"You are now going.\n\n{_trip_lines(ctx, trip)}\n\n"
        "If you can no longer come, please drop out so someone else can.",
        "promoted",
    )


def offer(ctx, member, trip, guest_name):
    text = (
        "A place has come free close to the trip. Everyone on the waiting list has been told, "
        "and the first to accept it in the club app gets it."
    )
    if guest_name:
        text += (
            f"\n\nYou are waiting with your guest {guest_name}, so you need 2 places. "
            "To take a single place, remove your guest first."
        )
    _send(
        ctx, member, f"A place is free: {trip['title']}",
        f"{text}\n\n{_trip_lines(ctx, trip)}",
        "offer",
    )


def cancelled(ctx, member, trip):
    _send(
        ctx, member, f"Cancelled: {trip['title']}",
        f"This trip has been cancelled.\n\n{_trip_lines(ctx, trip)}",
        "cancelled",
    )


def moved(ctx, member, trip, old_starts_at):
    _send(
        ctx, member, f"New time: {trip['title']}",
        f"This trip has moved. It was {when(ctx, old_starts_at)}. It is now:\n\n"
        f"{_trip_lines(ctx, trip)}\n\n"
        "Your booking or waiting list position is unchanged. If the new time does not suit you, "
        "please drop out.",
        "changed",
    )


def empty_places(ctx, contact, trip, free, waiting):
    _send(
        ctx, contact, f"Places still empty: {trip['title']}",
        f"{free} of {trip['places']} places are still empty. "
        f"Bookings on the waiting list: {waiting}.\n\n{_trip_lines(ctx, trip)}",
        "empty_place",
    )
