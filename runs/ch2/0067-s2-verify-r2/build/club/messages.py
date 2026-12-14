"""The wording of every email the club sends."""
from datetime import datetime
from zoneinfo import ZoneInfo


def when(tx, seconds):
    """A time as members read it: club time, 24-hour clock."""
    moment = datetime.fromtimestamp(seconds, ZoneInfo(tx.config["timezone"]))
    return f"{moment:%A} {moment.day} {moment:%B %Y} at {moment:%H:%M}"


def _send(tx, kind, member, subject, *paragraphs):
    greeting = f"Hello {member['name']},"
    tx.mail(kind, member["email"], subject, "\n\n".join([greeting, *paragraphs]) + "\n")


def _about(tx, trip):
    return f"{trip['title']}, {when(tx, trip['starts_at'])}"


def _with_guest(guest_name):
    return f" with your guest {guest_name}" if guest_name else ""


def login_link(tx, member, token):
    _send(tx, "login", member, "Your login link",
          "Use this link to log in. It works for 7 days.",
          f"{tx.config['login_url']}?token={token}",
          "If you didn't ask for it, you can ignore this email.")


def signed_up(tx, member, trip, guest_name, by_organiser):
    who = "An organiser has signed you up" if by_organiser else "You're signed up"
    _send(tx, "signup", member, f"You're going: {trip['title']}",
          f"{who}{_with_guest(guest_name)} for {_about(tx, trip)}.")


def joined_waiting_list(tx, member, trip, guest_name, position, by_organiser):
    who = "An organiser has put you" if by_organiser else "You're"
    _send(tx, "waiting", member, f"Waiting list: {trip['title']}",
          f"{who} on the waiting list{_with_guest(guest_name)} for {_about(tx, trip)}.",
          f"Your position is {position}. We'll email you if a place comes up.")


def guest_changed(tx, member, trip, guest_name, by_organiser):
    who = "An organiser has updated" if by_organiser else "You've updated"
    now = f"Your guest is now {guest_name}." if guest_name else "You no longer have a guest."
    _send(tx, "guest", member, f"Your guest: {trip['title']}",
          f"{who} your booking for {_about(tx, trip)}.", now)


def dropped_out(tx, member, trip, by_organiser):
    who = "An organiser has taken you off" if by_organiser else "You've dropped out of"
    _send(tx, "dropout", member, f"You're no longer on: {trip['title']}",
          f"{who} {_about(tx, trip)}.")


def given_place(tx, member, trip, guest_name):
    _send(tx, "promoted", member, f"You have a place: {trip['title']}",
          f"A place has come up, and you're now going{_with_guest(guest_name)} "
          f"on {_about(tx, trip)}.",
          "If you can't make it, please drop out so someone else can go.")


def place_offered(tx, member, trip, guest_name, fits):
    """A late free place. `fits` is False for a pair when only one is free."""
    if fits:
        room = f"There is room{' for you and ' + guest_name if guest_name else ''} on"
        how = "Log in and accept the place if you want it."
    else:
        room = f"One place is free, not enough for you and {guest_name}, on"
        how = ("Your booking keeps its turn. If you'd rather go without your guest, "
               "log in, remove them from your booking and accept the place.")
    _send(tx, "offer", member, f"Place free, first to accept: {trip['title']}",
          f"{room} {_about(tx, trip)}.",
          "This close to the start nobody is moved up automatically. Everyone "
          "waiting has been told, and the first to accept gets it.",
          how)


def trip_changed(tx, member, trip, old):
    changes = []
    if old["title"] != trip["title"]:
        changes.append(f"The name has changed from {old['title']} to {trip['title']}.")
    if old["starts_at"] != trip["starts_at"]:
        changes.append(f"The start has moved from {when(tx, old['starts_at'])} "
                       f"to {when(tx, trip['starts_at'])}.")
    _send(tx, "changed", member, f"Trip changed: {trip['title']}",
          *changes, "If you can no longer make it, please drop out.")


def trip_cancelled(tx, member, trip):
    _send(tx, "cancelled", member, f"Cancelled: {trip['title']}",
          f"{_about(tx, trip)} has been cancelled.")


def reminder(tx, member, trip, guest_name):
    _send(tx, "reminder", member, f"Reminder: {trip['title']}",
          f"You're going{_with_guest(guest_name)} on {_about(tx, trip)}.",
          "If you can't make it, please drop out so someone else can go.")


def empty_places(tx, address, trip, free, waiting):
    body = (f"{_about(tx, trip)} still has {free} of {trip['places']} places empty.\n\n"
            f"Bookings on the waiting list: {waiting}.\n")
    tx.mail("empty_place", address, f"Empty places: {trip['title']}", body)
