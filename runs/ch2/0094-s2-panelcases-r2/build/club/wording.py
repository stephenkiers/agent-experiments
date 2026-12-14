"""Email wording.

Each kind of mail has its own file in templates/, which the secretary may edit.
The text here is what is sent if that file is missing or has a mistake in it.
The first line of a template is "Subject: ...", then a blank line, then the body.
Words starting with $ are filled in by the service.
"""
import logging
import os
import string

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "templates")
log = logging.getLogger("club")

_SIGN_OFF = "\n\nThe walking club\n"
_TRIP = "$trip\n$when\n$details"


def _template(subject, body):
    return f"Subject: {subject}\n\nHello $first_name,\n\n{body}{_SIGN_OFF}"


BUILT_IN = {
    "login": _template(
        "Your login link",
        "Use this link to log in. It works for $days days.\n\n$link\n\n"
        "If you did not ask for it, you can ignore this email."),
    "signup_going": _template(
        "You are going: $trip",
        "You are going on this trip.\n$note\n" + _TRIP),
    "signup_waiting": _template(
        "You are on the waiting list: $trip",
        "You are on the waiting list, number $position.\n$note\n" + _TRIP),
    "guest_added": _template(
        "Guest added: $trip",
        "Your guest is now on your booking.\n$note\n" + _TRIP),
    "guest_changed": _template(
        "Guest changed: $trip",
        "The name of your guest has been changed.\n$note\n" + _TRIP),
    "guest_removed": _template(
        "Guest removed: $trip",
        "Your guest has been taken off your booking.\n$note\n" + _TRIP),
    "dropout": _template(
        "You have dropped out: $trip",
        "You are no longer signed up for this trip.\n$note\n" + _TRIP),
    "promoted": _template(
        "A place for you: $trip",
        "A place has come free and you are going.\n$note\n" + _TRIP),
    "accepted": _template(
        "You are going: $trip",
        "You have accepted the free place and you are going.\n$note\n" + _TRIP),
    "offer": _template(
        "A place is held for you: $trip",
        "One place is free and it is held for you until $deadline.\n"
        "There is only room for one, so if you accept, you come without your guest.\n"
        "Log in to accept it. If you do not, you stay on the waiting list.\n\n" + _TRIP),
    "free_place": _template(
        "A place is free: $trip",
        "A place is free and the first person to accept it gets it. Log in to accept.\n"
        "$note\n" + _TRIP),
    "time_changed": _template(
        "New time: $trip",
        "This trip has moved.\n\nWas: $old_when\nNow: $when\n\n"
        "You keep your place or your spot on the waiting list.\n\n$trip\n$details"),
    "cancelled": _template(
        "Cancelled: $trip",
        "This trip has been cancelled.\n\n$trip\n$when"),
    "reminder": _template(
        "Reminder: $trip, $when",
        "This is a reminder that you are going on this trip.\n$note\n" + _TRIP + "\n\n"
        "If you cannot come, please log in and drop out, or reply to this email "
        "and an organiser will do it for you."),
    "late_dropout": _template(
        "Late drop-out: $trip",
        "$member has dropped out close to the start.\n$note\n$trip\n$when\n\n"
        "Log in to see who is going and waiting, in case anyone needs a phone call."),
    "late_accept": _template(
        "Late place taken: $trip",
        "$member has accepted a free place close to the start.\n$note\n$trip\n$when\n\n"
        "Log in to see who is going and waiting."),
}

# Without these a mail would be no use, so leaving them out counts as a mistake.
REQUIRED = {"login": ("$link",), "offer": ("$deadline",), "time_changed": ("$when",)}
FIELDS = ("first_name", "trip", "when", "old_when", "details", "note", "position",
          "deadline", "member", "link", "days")


def _fill(text, kind, fields):
    for needed in REQUIRED.get(kind, ()):
        if needed not in text and needed.replace("$", "${") + "}" not in text:
            raise ValueError(f"{needed} is missing")
    first, _, body = text.partition("\n")
    if not first.lower().startswith("subject:") or not body.strip():
        raise ValueError("it needs a 'Subject:' first line and then some text")
    subject = string.Template(first[len("subject:"):].strip()).substitute(fields)
    if not subject:
        raise ValueError("the subject is empty")
    return " ".join(subject.split()), string.Template(body.lstrip("\n")).substitute(fields)


def render(kind, **given):
    """Return (subject, body) for one mail."""
    fields = dict.fromkeys(FIELDS, "")
    fields.update(given)
    path = os.path.join(TEMPLATE_DIR, kind + ".txt")
    try:
        with open(path, encoding="utf-8-sig") as handle:
            return _fill(handle.read(), kind, fields)
    except (OSError, ValueError, KeyError) as exc:
        log.error("Template %s has a mistake, built-in wording sent instead: %r", path, exc)
        return _fill(BUILT_IN[kind], kind, fields)
