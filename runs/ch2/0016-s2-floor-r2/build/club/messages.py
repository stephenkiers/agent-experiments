"""The wording of every email the service sends."""
from . import mail
from .clock import format_for_people

SIGN_OFF = "\n\nYour walking club"


def _send(conn, member, kind, subject, text):
    body = f"Hello {member['name']},\n\n{text}{SIGN_OFF}"
    mail.queue(conn, member["email"], kind, subject, body)


def _when(trip):
    return f"\"{trip['title']}\" on {format_for_people(trip['starts_at'])}"


def login_link(conn, member, token):
    _send(conn, member, "login", "Your login link",
          "Use this link to log in. It works once, for one hour.\n\n"
          f"https://club.example/login?token={token}\n\n"
          "If you did not ask for it, you can ignore this email.")


def welcome(conn, member):
    _send(conn, member, "welcome", "You have been added to the walking club",
          "You can now book trips. To log in, enter this email address and we "
          "will send you a link.")


def removed(conn, member):
    _send(conn, member, "removed", "Your club membership has ended",
          "An organiser has removed you from the club's booking system. Any "
          "places you had on upcoming trips have been released.")


def going(conn, member, trip):
    _send(conn, member, "going", f"You have a place: {trip['title']}",
          f"You have a place on {_when(trip)}. If you can no longer come, "
          "please drop out so that someone else can.")


def waiting(conn, member, trip, position):
    _send(conn, member, "waiting", f"You are on the waiting list: {trip['title']}",
          f"{_when(trip)} is full. You are number {position} on the waiting "
          "list, and we will email you if you get a place.")


def moved_to_waiting(conn, member, trip, position):
    _send(conn, member, "waiting", f"Moved to the waiting list: {trip['title']}",
          f"The number of places on {_when(trip)} has been reduced, and you no "
          f"longer have one. You are number {position} on the waiting list. We "
          "are sorry, and will email you if a place comes free.")


def dropped_out(conn, member, trip):
    _send(conn, member, "dropout", f"You have dropped out: {trip['title']}",
          f"You are no longer signed up for {_when(trip)}.")


def trip_changed(conn, member, old_trip, trip):
    _send(conn, member, "changed", f"Trip changed: {trip['title']}",
          f"A trip you signed up for has changed.\n\nIt was {_when(old_trip)}."
          f"\nIt is now {_when(trip)}.")


def trip_cancelled(conn, member, trip):
    _send(conn, member, "cancelled", f"Trip cancelled: {trip['title']}",
          f"{_when(trip)} has been cancelled.")


def reminder(conn, member, trip):
    _send(conn, member, "reminder", f"Reminder: {trip['title']}",
          f"You have a place on {_when(trip)}. If you cannot come, please "
          "drop out so that someone else can.")
