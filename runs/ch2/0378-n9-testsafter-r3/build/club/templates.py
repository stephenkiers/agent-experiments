"""Turns templates/<kind>.txt into a subject and body.

The wording below is the original, used if a file in templates/ is missing or broken.
Keep the two in step (a test checks it).
"""
import logging
import os
import string

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")

_TRIP = ("name", "trip_title", "trip_time")

# kind -> (placeholders it may use, placeholders it must use, original wording)
KINDS = {
    "login": (("name", "link"), ("link",), """Subject: Your login link

Hello {name},

Use this link to log in:

{link}

If you did not ask for it, you can ignore this email.
"""),
    "welcome": (("name",), (), """Subject: Welcome to the walking club sign-up

Hello {name},

You have been added to the club's trip sign-up. To log in, ask for a login link
using this email address, and we will email it to you.
"""),
    "signed_up": (_TRIP + ("guest_name",), (), """Subject: You have a place on {trip_title}

Hello {name},

You have a place on {trip_title}, {trip_time}.
Guest: {guest_name}
"""),
    "waiting": (_TRIP + ("position", "guest_name"), (), """Subject: Waiting list for {trip_title}

Hello {name},

You are number {position} on the waiting list for {trip_title}, {trip_time}.
Guest: {guest_name}

We will email you if a place comes up.
"""),
    "dropped_out": (_TRIP, (), """Subject: You are no longer signed up for {trip_title}

Hello {name},

You have been taken off {trip_title}, {trip_time}.
"""),
    "promoted": (_TRIP + ("guest_name",), (), """Subject: A place is yours on {trip_title}

Hello {name},

You now have a place on {trip_title}, {trip_time}.
Guest: {guest_name}

If you can no longer come, please drop out so that someone else can.
"""),
    "offer": (_TRIP + ("guest_name",), (), """Subject: A place is free on {trip_title} - first to accept gets it

Hello {name},

A place has come free on {trip_title}, {trip_time}. It goes to the first person
on the waiting list to accept it: log in to the club's sign-up page and accept.

Your guest: {guest_name}
If you have a guest and only one place is free when you accept, you get the place
on your own and your guest is taken off.
"""),
    "guest_changed": (_TRIP + ("guest_name",), (), """Subject: Your guest for {trip_title}

Hello {name},

Your booking for {trip_title}, {trip_time}, has changed.
Guest: {guest_name}
"""),
    "time_changed": (_TRIP + ("old_time",), (), """Subject: New time for {trip_title}

Hello {name},

{trip_title} has moved.
It was: {old_time}
It is now: {trip_time}

You keep your place, or your spot on the waiting list. If you cannot make the new
time, please drop out.
"""),
    "cancelled": (_TRIP, (), """Subject: Cancelled: {trip_title}

Hello {name},

{trip_title}, {trip_time}, has been cancelled.
"""),
    "reopened": (_TRIP, (), """Subject: Back on: {trip_title}

Hello {name},

{trip_title}, {trip_time}, was cancelled but is now back on.

You are booked as before, with your place or your spot on the waiting list. If you
can no longer come, please drop out.
"""),
    "reminder": (_TRIP + ("guest_name",), (), """Subject: Reminder: {trip_title}

Hello {name},

This is a reminder that you have a place on {trip_title}, {trip_time}.
Guest: {guest_name}

If you cannot come, please log in to the club's sign-up page and drop out of this
trip, or reply to this email.
"""),
    "late_dropout": (_TRIP + ("dropped_name", "waiting_list"), (), """Subject: Late drop-out: {trip_title}

Hello,

{dropped_name} has dropped out of {trip_title}, {trip_time}.

Waiting list:
{waiting_list}
"""),
}


def _fill(text, kind, values):
    """Returns (subject, body), or raises ValueError saying what is wrong with the text."""
    allowed, required, _ = KINDS[kind]
    used = set()
    for _, field, spec, conversion in string.Formatter().parse(text):
        if field is None:
            continue
        if field not in allowed or spec or conversion:
            raise ValueError(f"{{{field}}} cannot be used here")
        used.add(field)
    missing = set(required) - used
    if missing:
        raise ValueError(f"{{{missing.pop()}}} is missing")
    first, _, rest = text.partition("\n")
    if not first.startswith("Subject:") or not first[8:].strip():
        raise ValueError("the first line must be 'Subject: ...'")
    blank, _, body = rest.partition("\n")
    if blank.strip() or not body.strip():
        raise ValueError("the subject needs a blank line and then a message after it")
    subject = first[8:].strip().format(**values)
    return subject, body.format(**values)


def render(kind, values, folder=FOLDER):
    path = os.path.join(folder, f"{kind}.txt")
    try:
        with open(path, encoding="utf-8-sig") as handle:
            return _fill(handle.read(), kind, values)
    except (OSError, ValueError) as error:
        logging.getLogger("club").warning(
            "Template %s is broken (%s); sent the original wording instead", path, error)
        return _fill(KINDS[kind][2], kind, values)
