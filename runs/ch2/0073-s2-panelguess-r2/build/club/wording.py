"""Email wording. The secretary edits templates/<kind>.txt; BUILT_IN is the fallback.

A file is a 'Subject:' line, a blank line, then the body. $words are filled in.
"""
import logging
import os
from string import Template

log = logging.getLogger("club.wording")

# A file that drops one of these is treated as broken, as the mail would be useless.
REQUIRED = {"login": ("link",)}

BUILT_IN = {
    "login": """Subject: Your walking club login link

Hello $name,

Use this link to log in. It works for 7 days, as often as you like:

$link

If you didn't ask for it, you can ignore this email.
""",
    "welcome": """Subject: Welcome to the walking club

Hello $name,

You've been added to the club's trip bookings.

To log in, ask for a login link with this email address ($email). We'll send you a link; there
is no password.
""",
    "signed_up": """Subject: You have a place: $title

Hello $name,

You have a place on $title, $when.
$guest_line
$by_line
If you can't come, please log in and drop out, or reply to this email.
""",
    "waiting": """Subject: You're on the waiting list: $title

Hello $name,

You're number $position on the waiting list for $title, $when.
$guest_line
$free_line
$by_line
""",
    "guest_changed": """Subject: Your guest for $title

Hello $name,

Your booking for $title, $when, has been updated.
$guest_line
$by_line
""",
    "guest_removed": """Subject: Your guest is no longer booked: $title

Hello $name,

Your guest has been taken off $title, $when. Your own booking has not changed.
$by_line
""",
    "dropped_out": """Subject: You've dropped out: $title

Hello $name,

You're no longer booked on $title, $when.
$by_line
""",
    "promoted": """Subject: A place has come up: $title

Hello $name,

Good news: a place came free and you now have it, for $title, $when.
$guest_line
If you can't come, please log in and drop out, or reply to this email.
""",
    "place_free": """Subject: A place is free, first come first served: $title

Hello $name,

A place is free on $title, $when. Everyone on the waiting list has been told, and the first to
accept gets it. Log in and accept it if you can come.
$guest_line
""",
    "place_gone": """Subject: That place has been taken: $title

Hello $name,

The free place on $title, $when, has now been taken. You keep your spot on the waiting list.
""",
    "reminder": """Subject: Reminder: $title, $when

Hello $name,

A reminder that you have a place on $title, $when.
$guest_line
If you can't come, please log in and drop out so someone else can have the place. If you can't
log in, reply to this email.
""",
    "time_changed": """Subject: New time for $title

Hello $name,

$title has moved.

Was: $old_when
Now: $when

You keep your place or your spot on the waiting list. If the new time doesn't suit you, please
log in and drop out, or reply to this email.
""",
    "cancelled": """Subject: Cancelled: $title, $when

Hello $name,

$title, $when, has been cancelled.
$reason_line
""",
    "late_dropout": """Subject: Late drop-out: $title

Hello $name,

$change for $title, $when.
$free_line
Some members may not see email, so you may want to phone people on the waiting list.
""",
    "place_still_empty": """Subject: Still a free place: $title

Hello $name,

A place on $title, $when, was offered to the waiting list and nobody has taken it yet.
You may want to phone people who are waiting.
""",
}


def _fill(text, fields):
    head, separator, body = text.replace("\r\n", "\n").partition("\n\n")
    if not separator or not head.lower().startswith("subject:") or "\n" in head.strip():
        raise ValueError("needs a 'Subject:' line, a blank line, then the message")
    subject = Template(head[len("subject:"):].strip()).substitute(fields)
    body = Template(body).substitute(fields)
    if not subject or not body.strip():
        raise ValueError("subject or message is empty")
    # Optional lines that filled in as nothing shouldn't leave big gaps.
    while "\n\n\n" in body:
        body = body.replace("\n\n\n", "\n\n")
    return subject, body.strip() + "\n"


def render(templates_dir, kind, fields):
    """(subject, body) for one mail."""
    path = os.path.join(templates_dir, f"{kind}.txt")
    try:
        with open(path, encoding="utf-8-sig") as file:
            text = file.read()
        for word in REQUIRED.get(kind, ()):
            if f"${word}" not in text and f"${{{word}}}" not in text:
                raise ValueError(f"${word} is missing")
        return _fill(text, fields)
    except (OSError, ValueError, KeyError) as error:
        log.warning("using built-in wording for %s: %s: %s", kind, type(error).__name__, error)
        return _fill(BUILT_IN[kind], fields)
