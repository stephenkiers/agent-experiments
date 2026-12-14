"""The wording of every email.

No email ever contains a phone number, and members are only told other people's
first name and initial.
"""

from . import clock, mail

LOGIN_URL = "https://club.example/login"


def short_name(name):
    """'Mary Olsen' becomes 'Mary O.'."""
    words = name.split()
    if len(words) < 2:
        return name.strip()
    return f"{words[0]} {words[-1][0].upper()}."


def when(work, trip):
    local = clock.from_stored(trip["starts_at"]).astimezone(work.config.zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M} ({local:%Z})"


def _contacts(work, trip_id):
    return work.all(
        "SELECT m.* FROM contacts c JOIN members m ON m.id = c.member_id "
        "WHERE c.trip_id = ? AND m.active ORDER BY m.id", trip_id)


def _about_trip(work, member, trip, subject, text, kind="trip"):
    """An email about one trip.  Replies go to the trip's contacts."""
    contacts = _contacts(work, trip["id"])
    who = " or ".join(short_name(c["name"]) for c in contacts)
    footer = f"\n\nQuestions? Reply to this email to reach {who}." if who else ""
    body = (f"Hello {member['name']},\n\n{text}\n\n"
            f"Trip: {trip['title']}\nStarts: {when(work, trip)}{footer}\n")
    mail.queue(work, member["email"], f"{subject}: {trip['title']}", body, kind,
               reply_to=[c["email"] for c in contacts])


def _with_guest(guest_name):
    return f" and your guest {guest_name}" if guest_name else ""


def login_link(work, member, token, days):
    mail.queue(work, member["email"], "Your login link",
               f"Hello {member['name']},\n\nUse this link to log in:\n\n"
               f"{LOGIN_URL}?token={token}\n\n"
               f"It works for {days} days. If you did not ask for it, ignore this email.\n",
               "login")


def got_place(work, member, trip, guest_name, how="You are"):
    _about_trip(work, member, trip, "You have a place",
                f"{how} going on this trip. There is a place for you{_with_guest(guest_name)}.")


def moved_up(work, member, trip, guest_name):
    got_place(work, member, trip, guest_name,
              how="A place has come free and you have moved off the waiting list, so you are")


def waiting(work, member, trip, guest_name, position):
    _about_trip(work, member, trip, "You are on the waiting list",
                f"You{_with_guest(guest_name)} are number {position} on the waiting list. "
                "We will email you if a place comes free.")


def place_offered(work, member, trip):
    _about_trip(work, member, trip, "A place is free - first to accept gets it",
                "A place has come free close to the trip, so nobody is moved up "
                "automatically. Everyone waiting who could use it has been told, and "
                "the first to accept gets it.\n\nTo accept, log in at "
                f"{LOGIN_URL} and choose 'Accept' on this trip.")


def dropped_out(work, member, trip, guest_name):
    _about_trip(work, member, trip, "You are no longer signed up",
                f"You{_with_guest(guest_name)} have been taken off this trip.")


def guest_added(work, member, trip, guest_name):
    _about_trip(work, member, trip, "Guest added",
                f"{guest_name} has been added to your booking as your guest.")


def guest_removed(work, member, trip, guest_name):
    _about_trip(work, member, trip, "Guest removed",
                f"{guest_name} is no longer on your booking. Your own booking is unchanged.")


def late_dropout(work, trip, member, guest_name):
    """Tell the trip's contacts that someone has pulled out at short notice."""
    guest = f" (and their guest {guest_name})" if guest_name else ""
    for contact in _contacts(work, trip["id"]):
        if contact["id"] != member["id"]:
            _about_trip(work, contact, trip, "Late drop-out",
                        f"{member['name']}{guest} has dropped out close to the trip.")


def trip_changed(work, member, trip, old):
    changes = []
    if old["title"] != trip["title"]:
        changes.append(f"It was called '{old['title']}'.")
    if old["starts_at"] != trip["starts_at"]:
        changes.append(f"It was due to start on {when(work, old)}.")
    _about_trip(work, member, trip, "Trip changed",
                "A trip you are signed up or waiting for has changed. " + " ".join(changes))


def trip_cancelled(work, member, trip):
    _about_trip(work, member, trip, "Trip cancelled", "Sorry, this trip has been cancelled.")


def membership_ended(work, member, titles):
    mail.queue(work, member["email"], "Your club trips",
               f"Hello {member['name']},\n\nYour club membership has been closed, so you "
               "have been taken off these trips:\n\n" + "".join(f"- {t}\n" for t in titles),
               "membership")


def reminder(work, member, trip, guest_name):
    _about_trip(work, member, trip, "Reminder",
                f"This is a reminder that you{_with_guest(guest_name)} are going on this "
                f"trip.\n\nIf you can no longer come, please drop out: log in at {LOGIN_URL} "
                "and choose 'Drop out' on this trip, or reply to this email and an "
                "organiser will do it for you.", kind="reminder")
