"""Email wording.

The club edits the files in templates/. The text below is the original wording,
used when a file is missing or broken. A test keeps the two in step.
"""
import logging
import os
import re
from string import Template

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")

_SIGN_OFF = "\n\nThe walking club\n"


def _wording(subject, body):
    return f"Subject: {subject}\n\n{body}{_SIGN_OFF}"


DEFAULTS = {
    "login": _wording(
        "Your login link",
        "Hello,\n\nUse this link to log in to the walking club:\n\n$link\n\n"
        "It works for $days days.",
    ),
    "reminder": _wording(
        "Reminder: $title, $when",
        "Hello $first_name,\n\nThis is a reminder that you have a place on $title, $when.\n$guest_line\n\n"
        "If you can't come, please drop out in the club app, or reply to this email.",
    ),
    "signed_up": _wording(
        "You have a place: $title, $when",
        "Hello $first_name,\n\nYou have a place on $title, $when.\n$guest_line",
    ),
    "signed_up_by_organiser": _wording(
        "You have a place: $title, $when",
        "Hello $first_name,\n\nAn organiser has signed you up for $title, $when.\n$guest_line",
    ),
    "waiting": _wording(
        "You are on the waiting list: $title, $when",
        "Hello $first_name,\n\nYou are on the waiting list for $title, $when, at position $position.\n$guest_line",
    ),
    "waiting_by_organiser": _wording(
        "You are on the waiting list: $title, $when",
        "Hello $first_name,\n\nAn organiser has put you on the waiting list for $title, $when, "
        "at position $position.\n$guest_line",
    ),
    "dropped_out": _wording(
        "You have dropped out: $title, $when",
        "Hello $first_name,\n\nYou have dropped out of $title, $when.",
    ),
    "dropped_out_by_organiser": _wording(
        "You have been taken off: $title, $when",
        "Hello $first_name,\n\nAn organiser has taken you off $title, $when.",
    ),
    "guest_added": _wording(
        "Your guest: $title, $when",
        "Hello $first_name,\n\n$guest_name is now booked with you for $title, $when.\n$standing",
    ),
    "guest_renamed": _wording(
        "Your guest: $title, $when",
        "Hello $first_name,\n\nYour guest for $title, $when, is now $guest_name.\n$standing",
    ),
    "guest_removed": _wording(
        "Your guest: $title, $when",
        "Hello $first_name,\n\n$old_guest_name is no longer booked for $title, $when.\n$standing",
    ),
    "guest_removed_promoted": _wording(
        "You now have a place: $title, $when",
        "Hello $first_name,\n\nYou now have a place on $title, $when. $old_guest_name is no longer booked.",
    ),
    "promoted": _wording(
        "You now have a place: $title, $when",
        "Hello $first_name,\n\nYou now have a place on $title, $when.\n$guest_line\n\n"
        "If you can't come, please drop out in the club app, or reply to this email.",
    ),
    "place_offered": _wording(
        "A place is being held for you: $title, $when",
        "Hello $first_name,\n\nOne place is free on $title, $when, and it is held for you until $deadline.\n\n"
        "There is only room for you, so to take it you would come without $guest_name. "
        "Accept it in the club app.\n\nIf you do nothing you stay on the waiting list.",
    ),
    "place_free": _wording(
        "A place is free: $title, $when",
        "Hello $first_name,\n\nThere $free_places on $title, $when. The first to accept gets it.\n\n"
        "Accept in the club app. A member bringing a guest needs two free places.",
    ),
    "time_changed": _wording(
        "New time: $title is now $when",
        "Hello $first_name,\n\n$title has moved from $old_when to $when.\n\n"
        "Your booking is unchanged. If you can't come, please drop out in the club app.",
    ),
    "cancelled": _wording(
        "Cancelled: $title, $when",
        "Hello $first_name,\n\n$title on $when is cancelled.",
    ),
    "late_dropout": _wording(
        "Late change: $title, $when",
        "$news. This is for $title, $when.\n\nPhone: $phone",
    ),
}

# Wording without these would be useless, so a file that lacks one counts as broken.
REQUIRED = {"login": "link"}


def _render(source, values, required):
    first, _, body = source.replace("\r\n", "\n").partition("\n")
    if not first.startswith("Subject:") or not body.strip():
        raise ValueError("needs a 'Subject:' line followed by the message")
    subject = first[len("Subject:"):].strip()
    if not subject:
        raise ValueError("the subject is empty")
    if required and f"${required}" not in body and f"${{{required}}}" not in body:
        raise ValueError(f"the message must contain ${required}")
    message = Template(body.lstrip("\n")).substitute(values)
    # A placeholder that is empty, such as $guest_line, should not leave a gap.
    return Template(subject).substitute(values), re.sub(r"\n{3,}", "\n\n", message)


def render(kind, values, folder=FOLDER):
    """(subject, body) for one kind of mail."""
    required = REQUIRED.get(kind)
    path = os.path.join(folder, f"{kind}.txt")
    try:
        with open(path, encoding="utf-8-sig") as handle:
            return _render(handle.read(), values, required)
    except (OSError, ValueError, KeyError) as error:
        logging.error("using the original wording, because %s cannot be used: %r", path, error)
    return _render(DEFAULTS[kind], values, required)
