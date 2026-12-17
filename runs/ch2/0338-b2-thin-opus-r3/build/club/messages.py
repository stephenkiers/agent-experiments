"""The wording of every email the service sends.

Each function returns (subject, body). `when` is the trip's start already
written out in club time, e.g. "Saturday 1 May 2027 at 09:00".
"""

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


def describe_time(local):
    """'Saturday 1 May 2027 at 09:00' (24-hour clock, club time)."""
    return (f"{WEEKDAYS[local.weekday()]} {local.day} {MONTHS[local.month - 1]} "
            f"{local.year} at {local:%H:%M}")


def first_name(name):
    return name.split()[0] if name.split() else name


def _with_guest(guest_name):
    return f" (with your guest {guest_name})" if guest_name else ""


def _trip_lines(trip, when):
    lines = [f"Trip: {trip['title']}", f"When: {when}"]
    if trip["meeting_point"]:
        lines.append(f"Meeting point: {trip['meeting_point']}")
    return "\n".join(lines)


def _letter(name, paragraphs, club_name):
    return f"Hello {first_name(name)},\n\n" + "\n\n".join(paragraphs) + f"\n\n{club_name}\n"


def login_link(name, link, days, club_name):
    return ("Your login link", _letter(name, [
        f"Use this link to log in:\n{link}",
        f"It works for {days} days and can be used more than once. "
        "If you did not ask for it, you can ignore this email.",
    ], club_name))


def place_given(name, trip, when, guest_name, club_name):
    return (f"You have a place on {trip['title']}", _letter(name, [
        f"A place has come free and it is yours{_with_guest(guest_name)}. "
        "You have been moved up from the waiting list.",
        _trip_lines(trip, when),
        "If you can no longer come, please drop out so the place can go to someone else.",
    ], club_name))


def place_offer(name, trip, when, guest_name, club_name):
    need = "two places" if guest_name else "a place"
    return (f"A place is free on {trip['title']} - first to accept gets it", _letter(name, [
        f"There is {need} free for you{_with_guest(guest_name)} on this trip. Because it is "
        "close to the start, places are not handed out automatically: everyone waiting has "
        "been told, and the first to accept gets it.",
        _trip_lines(trip, when),
        "If you would like it, accept it now.",
    ], club_name))


def reminder(name, trip, when, guest_name, club_name):
    paragraphs = [f"This is a reminder that you have a place on this trip{_with_guest(guest_name)}.",
                  _trip_lines(trip, when)]
    if trip["description"]:
        paragraphs.append(trip["description"])
    paragraphs.append("If you can no longer come, please drop out as soon as you can so "
                      "someone on the waiting list can have your place.")
    return (f"Reminder: {trip['title']} on {when}", _letter(name, paragraphs, club_name))


def trip_cancelled(name, trip, when, club_name):
    return (f"Cancelled: {trip['title']}", _letter(name, [
        "Sorry, this trip has been cancelled by the organisers.",
        _trip_lines(trip, when),
    ], club_name))


def trip_changed(name, trip, when, changes, status, club_name):
    where = "you have a place" if status == "going" else "you are on the waiting list"
    return (f"Change to {trip['title']}", _letter(name, [
        f"The organisers have changed a trip {where} on:\n" +
        "\n".join(f"- {c}" for c in changes),
        _trip_lines(trip, when),
        "If you can no longer come, please drop out.",
    ], club_name))


def signed_up_for_you(name, trip, when, status, position, guest_name, club_name):
    if status == "going":
        outcome = f"You have a place{_with_guest(guest_name)}."
    else:
        outcome = (f"The trip is full, so you are number {position} on the waiting list"
                   f"{_with_guest(guest_name)}. We will email you if a place comes free.")
    return (f"You are signed up for {trip['title']}", _letter(name, [
        f"An organiser has signed you up for this trip. {outcome}",
        _trip_lines(trip, when),
    ], club_name))


def booking_changed_for_you(name, trip, when, guest_name, club_name):
    guest = f"Your guest is now {guest_name}." if guest_name else "You no longer have a guest."
    return (f"Your booking for {trip['title']} has changed", _letter(name, [
        f"An organiser has changed your booking. {guest}",
        _trip_lines(trip, when),
    ], club_name))


def dropped_for_you(name, trip, when, club_name):
    return (f"You are no longer on {trip['title']}", _letter(name, [
        "An organiser has taken you off this trip, as you asked. If this is a mistake, "
        "please contact the organisers.",
        _trip_lines(trip, when),
    ], club_name))


def accepted_for_you(name, trip, when, guest_name, club_name):
    return (f"You have a place on {trip['title']}", _letter(name, [
        f"An organiser has taken the free place for you{_with_guest(guest_name)}.",
        _trip_lines(trip, when),
    ], club_name))


def empty_place(trip, when, free, waiting, club_name):
    places = "1 place is" if free == 1 else f"{free} places are"
    if waiting:
        queue = (f"{waiting} booking(s) are on the waiting list, but none of them has "
                 "taken the place yet.")
    else:
        queue = "Nobody is on the waiting list."
    return (f"Empty place on {trip['title']}",
            f"Hello,\n\n{places} still empty on this trip.\n\n{_trip_lines(trip, when)}\n\n"
            f"{queue}\n\n{club_name}\n")
