"""The wording of every email. Each function returns (kind, subject, body)."""

SIGN_OFF = "\n\nThe walking club"


def when(config, starts_at):
    """A trip time as members should read it: club time, 24-hour."""
    local = starts_at.astimezone(config.timezone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def _message(kind, subject, *paragraphs):
    return kind, subject, "\n\n".join(p for p in paragraphs if p) + SIGN_OFF


def _actor(by_organiser, you, organiser):
    return organiser if by_organiser else you


def _guest(guest_name):
    return f"Your guest: {guest_name} (your booking takes 2 places)." if guest_name else ""


def login(token):
    return _message(
        "login",
        "Your login link",
        "Use this link to log in. It works for 7 days.",
        f"https://club.example/login?token={token}",
        "If you didn't ask for it, you can ignore this email.",
    )


def going(trip, date, guest_name, by_organiser):
    return _message(
        "signup",
        f"You have a place: {trip}",
        _actor(by_organiser, "You're signed up", "An organiser has signed you up")
        + f" for {trip} on {date}.",
        _guest(guest_name),
    )


def waiting(trip, date, position, guest_name, by_organiser):
    return _message(
        "waiting",
        f"You're on the waiting list: {trip}",
        _actor(by_organiser, "You've joined", "An organiser has added you to")
        + f" the waiting list for {trip} on {date}. You are number {position}.",
        _guest(guest_name),
        "You and your guest wait until there's room for you both. To take a single place "
        "on your own, remove your guest." if guest_name else "",
    )


def dropped_out(trip, date, by_organiser):
    return _message(
        "dropout",
        f"You're no longer on: {trip}",
        _actor(by_organiser, "You've dropped out of", "An organiser has taken you off")
        + f" {trip} on {date}.",
    )


def guest_changed(trip, date, guest_name, by_organiser):
    return _message(
        "booking_changed",
        f"Your booking has changed: {trip}",
        _actor(by_organiser, "You've changed", "An organiser has changed")
        + f" your booking for {trip} on {date}.",
        _guest(guest_name) or "You no longer have a guest on this trip.",
    )


def promoted(trip, date, guest_name):
    return _message(
        "promoted",
        f"A place has come up: you're going on {trip}",
        f"A place became free and you've moved off the waiting list. You're now going on "
        f"{trip} on {date}.",
        _guest(guest_name),
        "If you can't make it, please drop out so someone else can go.",
    )


def place_free(trip, date):
    return _message(
        "place_free",
        f"A place is free, first to accept gets it: {trip}",
        f"A place has come free on {trip} on {date}. Because the trip is soon, it isn't "
        "given out automatically: everyone waiting has been told, and the first to accept "
        "gets it.",
        "Log in and accept the place if you want to come. You stay on the waiting list "
        "if you don't.",
    )


def date_changed(trip, old_date, new_date):
    return _message(
        "trip_changed",
        f"New date or time: {trip}",
        f"{trip} has moved from {old_date} to {new_date}.",
        "Your place, or your position on the waiting list, is unchanged. If you can't "
        "make the new time, please drop out.",
    )


def cancelled(trip, date):
    return _message("cancelled", f"Cancelled: {trip}", f"{trip} on {date} has been cancelled.")


def reminder(trip, date, guest_name, contacts):
    return _message(
        "reminder",
        f"Reminder: {trip}",
        f"You're going on {trip} on {date}.",
        _guest(guest_name),
        f"Trip contacts: {', '.join(contacts)}." if contacts else "",
        "If you can't make it, please drop out so someone else can go.",
    )


def empty_places(trip, date, free, waiting_count):
    return _message(
        "empty_place",
        f"Empty places: {trip}",
        f"{trip} on {date} still has {free} empty place{'s' if free != 1 else ''}.",
        f"Bookings on the waiting list: {waiting_count}.",
    )
