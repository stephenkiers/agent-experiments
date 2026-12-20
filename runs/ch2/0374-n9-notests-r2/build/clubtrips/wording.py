"""Email wording. The secretary edits templates/<kind>.txt; STANDARD is used if a file is broken."""
import logging
import os
from string import Template

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")

PLACEHOLDERS = (
    "name", "trip_title", "starts_at", "old_starts_at", "meeting_point",
    "link", "position", "reason", "member_name", "news",
)

STANDARD = {
    "login": """Subject: Your login link

Hello $name,

Use this link to log in:

$link

It works for a few days, and you can use it more than once.
""",
    "welcome": """Subject: Welcome to the walking club's trip sign-up

Hello $name,

You can now sign up for club trips. To log in, ask for a login link using this email address.
""",
    "going": """Subject: You're going: $trip_title

Hello $name,

You have a place on $trip_title, $starts_at.
Meeting point: $meeting_point
""",
    "waiting": """Subject: You're on the waiting list: $trip_title

Hello $name,

You are number $position on the waiting list for $trip_title, $starts_at.
We will email you if a place comes free.
""",
    "guest_added": """Subject: Guest added: $trip_title

Hello $name,

Your guest has been added to your booking for $trip_title, $starts_at.
""",
    "guest_removed": """Subject: Guest removed: $trip_title

Hello $name,

Your guest has been taken off your booking for $trip_title, $starts_at. Your own booking stays.
""",
    "dropped_out": """Subject: You've dropped out: $trip_title

Hello $name,

You are no longer signed up for $trip_title, $starts_at.
""",
    "promoted": """Subject: You've got a place: $trip_title

Hello $name,

A place came free and it is yours: you are now going on $trip_title, $starts_at.
Meeting point: $meeting_point

If you can't come, please log in and drop out so that someone else can.
""",
    "place_offered": """Subject: A place is free: $trip_title

Hello $name,

A place has come free on $trip_title, $starts_at.
It goes to the first person on the waiting list to accept it. Log in and accept it if you can come.
You do not have the place until you accept.
""",
    "place_taken": """Subject: The place has gone: $trip_title

Hello $name,

The free place on $trip_title, $starts_at, is no longer available.
You do not have a place, but you are still on the waiting list.
""",
    "reminder": """Subject: Reminder: $trip_title

Hello $name,

You are going on $trip_title, $starts_at.
Meeting point: $meeting_point

If you can't come, please drop out: log in (ask for a login link with this email address) and
drop out of the trip, or reply to this email and an organiser will do it for you.
""",
    "time_changed": """Subject: New time: $trip_title

Hello $name,

$trip_title has moved.
It was: $old_starts_at
It is now: $starts_at

You keep your place or your spot on the waiting list. If you can't make the new time, please drop out.
""",
    "cancelled": """Subject: Cancelled: $trip_title

Hello $name,

$trip_title, $starts_at, has been cancelled.
Reason: $reason
""",
    "reopened": """Subject: Back on: $trip_title

Hello $name,

$trip_title, $starts_at, is back on.
Meeting point: $meeting_point

Your booking is as it was before the trip was cancelled. If you can't come, please log in and drop out.
""",
    "contact_news": """Subject: Trip news: $trip_title

Hello $name,

$news

Trip: $trip_title, $starts_at.
You may want to phone anyone who might not see email.
""",
    "empty_place": """Subject: Still an empty place: $trip_title

Hello $name,

There is still an empty place on $trip_title, $starts_at.
You may want to phone someone on the waiting list.
""",
}


def _fill(text, values):
    first, blank, body = (text.split("\n", 2) + ["", ""])[:3]
    if not first.startswith("Subject:") or blank.strip():
        raise ValueError("it must start with a 'Subject:' line followed by a blank line")
    subject = Template(first[len("Subject:"):].strip()).substitute(values)
    return " ".join(subject.split()), Template(body).substitute(values)


def render(kind, fields):
    """Return (subject, body) for an email of this kind."""
    values = {name: "" for name in PLACEHOLDERS}
    values.update(fields)
    try:
        with open(os.path.join(FOLDER, kind + ".txt"), encoding="utf-8-sig") as f:
            text = f.read()
        if kind == "login" and "$link" not in text and "${link}" not in text:
            raise ValueError("the login email must contain $link")
        return _fill(text, values)
    except (OSError, ValueError, KeyError) as e:
        logging.error("templates/%s.txt is broken, so the standard wording was used: %r", kind, e)
        return _fill(STANDARD[kind], values)
