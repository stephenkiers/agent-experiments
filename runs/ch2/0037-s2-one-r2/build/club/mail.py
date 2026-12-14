"""The wording of every email the club sends."""
from . import clock

SIGN_OFF = "\n\n-- \nThe walking club"


def when(tx, trip):
    local = clock.parse(trip["starts_at"]).astimezone(tx.config.timezone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def _send(tx, to, subject, body, kind):
    tx.send(to, subject, body + SIGN_OFF, kind)


def _about_trip(tx, member, trip, subject, text, kind):
    body = f"Hello {member['name']},\n\n{text}\n\nTrip: {trip['title']}\nStarts: {when(tx, trip)}"
    _send(tx, member["email"], f"{subject}: {trip['title']}", body, kind)


def login_link(tx, member, token):
    body = (f"Hello {member['name']},\n\nUse this link to log in. It works for 7 days.\n\n"
            f"https://club.example/login?token={token}")
    _send(tx, member["email"], "Your login link", body, "login")


def booking(tx, member, trip, status, guest_name, position=None, can_accept=False, by_organiser=False):
    """Confirms a new or changed booking."""
    actor = "An organiser has updated your booking. " if by_organiser else ""
    if status == "going":
        subject, text = "You have a place", f"{actor}You have a place on this trip."
    else:
        subject = "You are on the waiting list"
        text = f"{actor}You are on the waiting list, at position {position}."
        if can_accept:
            text += " There is a place free now: sign in and accept it to take it."
    if guest_name:
        text += f"\nYour guest: {guest_name}."
    _about_trip(tx, member, trip, subject, text, "booking")


def dropped_out(tx, member, trip, by_organiser=False):
    text = ("An organiser has taken you off this trip." if by_organiser
            else "You have dropped out of this trip.")
    _about_trip(tx, member, trip, "You are no longer signed up", text, "dropout")


def moved_up(tx, member, trip, guest_name):
    text = "A place has come free and it is yours. You are no longer on the waiting list."
    if guest_name:
        text += f"\nYour guest {guest_name} has a place too."
    text += "\nIf you cannot come, please drop out so someone else can."
    _about_trip(tx, member, trip, "You now have a place", text, "promotion")


def place_offered(tx, member, trip):
    text = ("A place has come free close to the trip. Everyone on the waiting list who could "
            "take it has been told, and the first to accept gets it.\n"
            "To take it, sign in and accept the place on the trip.")
    _about_trip(tx, member, trip, "A place is free", text, "offer")


def cancelled(tx, member, trip):
    _about_trip(tx, member, trip, "Trip cancelled", "This trip has been cancelled.", "cancelled")


def rescheduled(tx, member, trip):
    text = ("The start time of this trip has changed. The new time is below.\n"
            "If you can no longer come, please drop out.")
    _about_trip(tx, member, trip, "New start time", text, "change")


def reminder(tx, member, trip, guest_name):
    text = "A reminder that you have a place on this trip."
    if guest_name:
        text += f"\nYour guest: {guest_name}."
    text += "\nIf you cannot come, please drop out so someone else can."
    _about_trip(tx, member, trip, "Reminder", text, "reminder")


def empty_places(tx, to, trip, free, waiting):
    body = (f"{free} place(s) still empty on this trip.\n"
            f"Bookings on the waiting list: {waiting}.\n\n"
            f"Trip: {trip['title']}\nStarts: {when(tx, trip)}")
    _send(tx, to, f"Empty places: {trip['title']}", body, "empty_place")
