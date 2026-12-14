"""The words of every email. The files in templates/ win; these are the fallback."""

import logging
import os
import re
from string import Template

log = logging.getLogger("club")
FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")

SIGN_OFF = "\n\nThe walking club"


def _standard(subject, body):
    return subject, f"Hello $name,\n\n{body}{SIGN_OFF}"


MAILS = {
    "login": _standard(
        "Your login link",
        "Use this link to log in. It works for seven days.\n\n$link\n\n"
        "If you did not ask for it, you can ignore this email."),
    "signed_up": _standard(
        "You're going: $trip", "You have a place on $trip on $when.\n\n$note\n\n$details"),
    "waiting": _standard(
        "Waiting list: $trip",
        "You are on the waiting list for $trip on $when.\n\n$note\n\n$details"),
    "dropped_out": _standard(
        "You've dropped out: $trip", "You are no longer booked on $trip on $when.\n\n$note"),
    "guest_changed": _standard(
        "Your booking has changed: $trip",
        "Your booking for $trip on $when has changed.\n\n$note"),
    "promoted": _standard(
        "You're going: $trip", "Your booking for $trip on $when.\n\n$changes\n\n$note\n\n$details"),
    "place_free": _standard(
        "A place is free: $trip", "There is room on $trip on $when.\n\n$note"),
    "place_offered": _standard(
        "A place is held for you: $trip", "There is room on $trip on $when.\n\n$note"),
    "place_gone": _standard(
        "That place has gone: $trip", "About $trip on $when:\n\n$note"),
    "reminder": _standard(
        "Reminder: $trip on $when",
        "This is a reminder that you are going on $trip on $when.\n\n$note\n\n$details\n\n"
        "If you can't come, please log in and drop out so someone else can have your place. "
        "If you can't log in, reply to this email."),
    "trip_changed": _standard(
        "Change to $trip", "$trip has changed. You keep your booking.\n\n$changes\n\n$note"),
    "trip_cancelled": _standard(
        "Cancelled: $trip", "$trip on $when has been cancelled."),
    "place_opened": (
        "Late change: $trip",
        "$note\n\nTrip: $trip on $when\n$free_places\n\n"
        "Waiting, in order (you may want to phone them):\n$waiting"),
}

PHRASES = {
    "guest": "Your guest $guest is booked too.",
    "guest_gone": "$guest is no longer booked.",
    "position": "You are $position on the waiting list.",
    "by_organiser": "An organiser made this change for you.",
    "now_going": "You now have a place: you are going.",
    "offered": "$free_places The first to accept gets it, so log in and accept if you can come.",
    "alone": "Only one place is free, so if you accept it you will come without your guest $guest.",
    "held": "One place is being held for you until $until. Accept it to come without your guest "
            "$guest (or remove your guest to take it). If you do nothing you keep your spot in "
            "the queue.",
    "gone": "The free place you were told about has gone. You are still $position on the "
            "waiting list.",
    "new_title": "New name: $new (was $old)",
    "new_time": "New time: $new (was $old)",
    "dropped": "$who dropped out.",
    "removed": "$who was removed from the club.",
    "places_changed": "The number of places was changed.",
}


def _read(filename):
    try:
        with open(os.path.join(FOLDER, filename), encoding="utf-8") as handle:
            return handle.read()
    except (OSError, UnicodeError) as problem:
        log.warning("Using the standard wording: cannot read templates/%s (%s)", filename, problem)
        return None


def phrase(key, **values):
    """One sentence, from templates/phrases.txt ('key: sentence' lines)."""
    for line in (_read("phrases.txt") or "").splitlines():
        name, colon, text = line.partition(":")
        if colon and name.strip() == key and text.strip():
            try:
                return Template(text.strip()).substitute(values)
            except (KeyError, ValueError):
                log.warning("Using the standard wording: the '%s' line in phrases.txt is broken", key)
    return Template(PHRASES[key]).substitute(values)


def _fill(subject, body, values):
    subject = Template(subject).substitute(values).strip()
    body = Template(body).substitute(values)
    return " ".join(subject.split()), re.sub(r"\n{3,}", "\n\n", body).strip() + "\n"


def render(kind, **values):
    """(subject, body) for one kind of mail. A template file is 'Subject: ...', a blank line, text."""
    text = _read(f"{kind}.txt")
    if text is not None:
        first, _, body = text.partition("\n")
        complete = kind != "login" or re.search(r"\$\{?link\b", body)
        if first.startswith("Subject:") and body.strip() and complete:
            try:
                return _fill(first[len("Subject:"):], body, values)
            except (KeyError, ValueError) as problem:
                log.warning("Using the standard wording: templates/%s.txt has an error (%s)",
                            kind, problem)
        else:
            log.warning("Using the standard wording: templates/%s.txt is incomplete", kind)
    return _fill(*MAILS[kind], values)
