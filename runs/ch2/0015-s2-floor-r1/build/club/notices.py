"""The wording of every email. `member` and `trip` are database rows."""

from datetime import timedelta

from . import mail
from .clock import to_words
from .config import LOGIN_LINK_LIFETIME, LOGIN_URL


def _send(db, member, kind, subject, text):
    body = f"Hello {member['name']},\n\n{text}\n\nThe walking club\n"
    mail.queue(db, member["email"], subject, body, kind)


def _when(trip):
    return f"\"{trip['title']}\" on {to_words(trip['starts_at'])}"


def login_link(db, member, token):
    minutes = LOGIN_LINK_LIFETIME // timedelta(minutes=1)
    _send(db, member, "login", "Your login link",
          f"Use this link to log in. It works once, within {minutes} minutes.\n\n{LOGIN_URL}{token}\n\n"
          "If you did not ask for it, you can ignore this email.")


def welcome(db, member):
    _send(db, member, "welcome", "Welcome to the walking club",
          "You have been added as a member. To sign up for trips, log in with "
          "this email address and we will send you a link.")


def removed(db, member, trips):
    text = "Your membership has been removed, so you can no longer log in."
    if trips:
        text += " You have also been taken off:\n\n" + "\n".join(_when(t) for t in trips)
    _send(db, member, "removed", "Your membership has been removed", text)


def going(db, member, trip):
    _send(db, member, "going", f"You have a place: {trip['title']}",
          f"You are signed up for {_when(trip)}.\n\n"
          "If you cannot come, please drop out so someone else can.")


def waiting(db, member, trip, position):
    _send(db, member, "waiting", f"You are on the waiting list: {trip['title']}",
          f"{_when(trip)} is full. You are number {position} on the waiting list. "
          "We will email you if you get a place.")


def dropped_out(db, member, trip):
    _send(db, member, "dropout", f"You have dropped out: {trip['title']}",
          f"You are no longer signed up for {_when(trip)}.")


def promoted(db, member, trip):
    _send(db, member, "promoted", f"A place is yours: {trip['title']}",
          f"A place has come free and you are now going on {_when(trip)}.\n\n"
          "If you cannot come, please drop out so someone else can.")


def moved_to_waiting(db, member, trip, position):
    _send(db, member, "moved-to-waiting", f"You no longer have a place: {trip['title']}",
          f"Sorry, there are now fewer places on {_when(trip)}. You are number "
          f"{position} on the waiting list and we will email you if a place comes free.")


def changed(db, member, old, new):
    _send(db, member, "changed", f"Trip changed: {new['title']}",
          f"A trip you signed up for has changed.\n\nBefore: {_when(old)}\nNow: {_when(new)}")


def cancelled(db, member, trip):
    _send(db, member, "cancelled", f"Trip cancelled: {trip['title']}",
          f"Sorry, {_when(trip)} has been cancelled.")


def reminder(db, member, trip):
    _send(db, member, "reminder", f"Reminder: {trip['title']}",
          f"This is a reminder that you are going on {_when(trip)}.\n\n"
          "If you can no longer come, please drop out before it starts.")
