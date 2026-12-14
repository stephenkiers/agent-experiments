"""The wording of every email. Each function queues one message."""

from . import clock


def when(unit, starts_at):
    """A trip's start in club time, e.g. "Saturday 1 May 2027 at 09:00"."""
    local = clock.parse(starts_at).astimezone(unit.config.timezone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def _to_member(unit, member, kind, subject, *lines):
    body = "\n\n".join([f"Hello {member['name']},", *lines])
    unit.send(member["email"], kind, subject, body)


def _trip_line(unit, trip):
    return f"{trip['title']}, {when(unit, trip['starts_at'])}."


def _guest(booking_guest):
    return f" with your guest {booking_guest}" if booking_guest else ""


def login(unit, member, token):
    _to_member(
        unit, member, "login", "Your login link",
        "Use this link to log in. It works for seven days.",
        f"https://club.example/login?token={token}",
    )


def signed_up(unit, member, trip, guest, by_organiser):
    who = "An organiser has signed you up" if by_organiser else "You are signed up"
    _to_member(
        unit, member, "signup", f"You have a place: {trip['title']}",
        f"{who}{_guest(guest)} for:", _trip_line(unit, trip),
    )


def waiting(unit, member, trip, guest, position, by_organiser, free_now):
    who = "An organiser has put you" if by_organiser else "You are"
    lines = [
        f"{who}{_guest(guest)} on the waiting list, at number {position}, for:",
        _trip_line(unit, trip),
    ]
    if free_now:
        lines.append(
            "There is a free place now, offered to everyone waiting. "
            "Accept it on the trip page: the first to accept gets it."
        )
    _to_member(unit, member, "waiting", f"Waiting list: {trip['title']}", *lines)


def promoted(unit, member, trip, guest):
    _to_member(
        unit, member, "promoted", f"A place has come up: {trip['title']}",
        f"Good news: you now have a place{_guest(guest)}, from the waiting list, for:",
        _trip_line(unit, trip),
        "If you can no longer come, please drop out so someone else can.",
    )


def offer(unit, member, trip, guest, free):
    places = "1 place is" if free == 1 else f"{free} places are"
    lines = [f"{places} free on a trip you are waiting for:", _trip_line(unit, trip)]
    if guest and free < 2:
        lines.append(
            f"You are booked with your guest {guest}, so you need two places. "
            "To take one on your own, first remove your guest."
        )
    else:
        lines.append("Accept it on the trip page: the first to accept gets it.")
    _to_member(unit, member, "offer", f"Free place: {trip['title']}", *lines)


def guest_changed(unit, member, trip, guest, by_organiser):
    who = "An organiser has" if by_organiser else "You have"
    change = f"set your guest to {guest}" if guest else "removed your guest"
    _to_member(
        unit, member, "guest", f"Guest changed: {trip['title']}",
        f"{who} {change} for:", _trip_line(unit, trip),
    )


def dropped_out(unit, member, trip, by_organiser):
    who = "An organiser has taken you off" if by_organiser else "You have dropped out of"
    _to_member(
        unit, member, "dropout", f"Dropped out: {trip['title']}",
        f"{who} this trip:", _trip_line(unit, trip),
    )


def trip_changed(unit, member, trip, old_trip):
    _to_member(
        unit, member, "change", f"Trip changed: {trip['title']}",
        "A trip you are booked or waiting for has changed.",
        f"Before: {_trip_line(unit, old_trip)}\nNow: {_trip_line(unit, trip)}",
    )


def cancelled(unit, member, trip):
    _to_member(
        unit, member, "cancelled", f"Cancelled: {trip['title']}",
        "Sorry, this trip has been cancelled:", _trip_line(unit, trip),
    )


def reminder(unit, member, trip, guest):
    _to_member(
        unit, member, "reminder", f"Reminder: {trip['title']}",
        f"A reminder that you have a place{_guest(guest)} on:", _trip_line(unit, trip),
        "If you can no longer come, please drop out so someone else can.",
    )


def empty_places(unit, address, trip, free, waiting_count):
    places = "1 place is" if free == 1 else f"{free} places are"
    unit.send(
        address, "empty_places", f"Empty places: {trip['title']}",
        f"{places} still empty on:\n\n{_trip_line(unit, trip)}\n\n"
        f"Bookings on the waiting list: {waiting_count}.",
    )
