"""The wording of every email the club sends."""

SITE = "https://club.example"
SIGN_OFF = "\n\nThe walking club"


def _send(tx, member, kind, subject, *paragraphs):
    greeting = f"Hello {member['name']},"
    body = "\n\n".join([greeting, *paragraphs]) + SIGN_OFF
    tx.send(member["email"], subject, body, kind)


def _when(tx, trip):
    return f"{trip['title']}, {tx.config.spoken(trip['starts_at'])}"


def _link(trip):
    return f"{SITE}/trips/{trip['id']}"


def _with_guest(guest_name):
    return f" with your guest {guest_name}" if guest_name else ""


def _actor(by_organiser):
    return "An organiser has" if by_organiser else "You have"


def login_link(tx, member, token):
    _send(
        tx, member, "login", "Your login link",
        f"Use this link to log in:\n{SITE}/login?token={token}",
        "It works for 7 days, as many times as you need.",
    )


def booked(tx, member, trip, guest_name, by_organiser):
    """A new place, or a change of guest on one already held."""
    _send(
        tx, member, "booked", f"You're going: {trip['title']}",
        f"{_actor(by_organiser)} booked you a place{_with_guest(guest_name)} on:\n{_when(tx, trip)}",
        f"To drop out, go to {_link(trip)}",
    )


def waiting(tx, member, trip, guest_name, position, by_organiser):
    _send(
        tx, member, "waiting", f"Waiting list: {trip['title']}",
        f"{_actor(by_organiser)} put you on the waiting list{_with_guest(guest_name)} for:\n"
        f"{_when(tx, trip)}",
        f"You are number {position} on the list. We'll email you if a place comes free.",
        _link(trip),
    )


def promoted(tx, member, trip, guest_name):
    _send(
        tx, member, "promoted", f"You've got a place: {trip['title']}",
        f"A place has come free, so you are now going{_with_guest(guest_name)} on:\n"
        f"{_when(tx, trip)}",
        f"If you can't make it, please drop out at {_link(trip)}",
    )


def place_free(tx, member, trip, free, guest_name):
    if guest_name and free < 2:
        how = (
            f"Your booking includes {guest_name}, so it needs two places. To take one place "
            "on your own, remove your guest and then accept."
        )
    else:
        how = "The first person to accept gets it."
    _send(
        tx, member, "place-free", f"A place is free: {trip['title']}",
        f"A place has come free on:\n{_when(tx, trip)}",
        how,
        f"Accept it at {_link(trip)}",
    )


def dropped_out(tx, member, trip, by_organiser):
    what = "An organiser has taken you off" if by_organiser else "You have dropped out of"
    _send(tx, member, "dropped-out", f"Dropped out: {trip['title']}", f"{what}:\n{_when(tx, trip)}")


def changed(tx, member, before, after):
    _send(
        tx, member, "changed", f"Trip changed: {after['title']}",
        f"A trip you're signed up for has changed. It was:\n{_when(tx, before)}",
        f"It is now:\n{_when(tx, after)}",
        _link(after),
    )


def cancelled(tx, member, trip):
    _send(
        tx, member, "cancelled", f"Cancelled: {trip['title']}",
        f"Sorry, this trip has been cancelled:\n{_when(tx, trip)}",
    )


def reminder(tx, member, trip, guest_name):
    _send(
        tx, member, "reminder", f"Reminder: {trip['title']}",
        f"You're going{_with_guest(guest_name)} on:\n{_when(tx, trip)}",
        f"If you can no longer come, please drop out at {_link(trip)} so someone else can "
        "have the place. You can do this up to the start of the trip.",
    )
