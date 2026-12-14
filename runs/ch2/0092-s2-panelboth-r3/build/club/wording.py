"""Turns templates/<kind>.txt into a subject and body.

The files in templates/ are the club's to edit. STANDARD below is the fallback used when a file is
missing or broken, so that the message still goes.
"""
import logging
from pathlib import Path
from string import Template

FOLDER = Path(__file__).resolve().parent.parent / "templates"

# Variables a template of each kind may use, besides $name, and $trip_title / $trip_time.
EXTRA = {
    "login": {"link"},
    "signup": {"guest_name", "how_to_drop_out"},
    "waiting": {"guest_name", "position", "how_to_drop_out"},
    "promoted": {"guest_name", "how_to_drop_out"},
    "place_free": {"guest_name", "position"},
    "reminder": {"guest_name", "how_to_drop_out"},
    "dropout": set(),
    "trip_changed": {"old_title", "old_time", "how_to_drop_out"},
    "trip_cancelled": set(),
    "organiser_alert": {"member_name"},
    "empty_place": set(),
}
# A template without these would be useless, so it counts as broken.
REQUIRED = {"login": "link", "reminder": "how_to_drop_out"}

STANDARD = {
    "login": """Subject: Your login link

Hello $name,

Use this link to log in. It works for 7 days.

$link

If you didn't ask for it, you can ignore this email.
""",
    "signup": """Subject: You have a place: $trip_title

Hello $name,

You have a place on $trip_title, $trip_time.
Guest: $guest_name

$how_to_drop_out
""",
    "waiting": """Subject: You're on the waiting list: $trip_title

Hello $name,

You are on the waiting list for $trip_title, $trip_time.
Your position: $position
Guest: $guest_name

We will email you if a place comes up.

$how_to_drop_out
""",
    "promoted": """Subject: A place is yours: $trip_title

Hello $name,

Good news: you now have a place on $trip_title, $trip_time.
Guest: $guest_name

$how_to_drop_out
""",
    "place_free": """Subject: A place is free: $trip_title

Hello $name,

A place has come free on $trip_title, $trip_time.

It goes to the first person on the waiting list to accept it, so log in and accept if you can come.
If you have a guest and only one place is free, remove your guest first and then accept.
""",
    "reminder": """Subject: Reminder: $trip_title, $trip_time

Hello $name,

A reminder that you have a place on $trip_title, $trip_time.
Guest: $guest_name

$how_to_drop_out
""",
    "dropout": """Subject: You're off the trip: $trip_title

Hello $name,

You are no longer signed up for $trip_title, $trip_time.
If this is a mistake, sign up again or reply to this email.
""",
    "trip_changed": """Subject: Changed: $trip_title

Hello $name,

A trip you are signed up or waiting for has changed.

Was: $old_title, $old_time
Now: $trip_title, $trip_time

You keep your place or your spot on the waiting list.

$how_to_drop_out
""",
    "trip_cancelled": """Subject: Cancelled: $trip_title

Hello $name,

We're sorry: $trip_title, $trip_time, has been cancelled.
""",
    "organiser_alert": """Subject: Late change: $trip_title

Hello $name,

There has been a late drop-out, or a free place has been offered, on $trip_title, $trip_time.
Concerning: $member_name

Please check the trip and phone anyone who may not see their email.
""",
    "empty_place": """Subject: Still an empty place: $trip_title

Hello $name,

There is still an empty place on $trip_title, $trip_time, and people are waiting.
You may want to phone them.
""",
}


def render(kind, values):
    """Return (subject, body) for one message."""
    allowed = {"name"} | EXTRA[kind]
    if kind != "login":
        allowed |= {"trip_title", "trip_time"}
    values = {key: values[key] for key in allowed}
    try:
        text = (FOLDER / f"{kind}.txt").read_text(encoding="utf-8-sig")
        return _fill(kind, text, values)
    except (OSError, ValueError, KeyError) as error:
        logging.warning("templates/%s.txt cannot be used (%r); sending the standard wording",
                        kind, error)
        return _fill(kind, STANDARD[kind], values)


def _fill(kind, text, values):
    subject, _, body = text.replace("\r\n", "\n").partition("\n")
    blank, _, body = body.partition("\n")
    if not subject.startswith("Subject:") or blank.strip() or not body.strip():
        raise ValueError("expected 'Subject: ...', a blank line, then the message")
    required = REQUIRED.get(kind)
    if required and f"${required}" not in body and f"${{{required}}}" not in body:
        raise ValueError(f"${required} is missing")
    subject = Template(subject[len("Subject:"):].strip()).substitute(values)
    if not subject:
        raise ValueError("the subject is empty")
    return subject, Template(body).substitute(values)
