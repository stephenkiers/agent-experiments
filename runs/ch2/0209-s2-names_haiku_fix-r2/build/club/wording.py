"""The wording of every email, and how the templates/ folder is read.

Each kind of email has a file templates/<kind>.txt. Its first line is
"Subject: ...", then a blank line, then the body. Placeholders are $name,
$trip_title and so on (see PLACEHOLDERS). Use $$ for a literal dollar sign.

STANDARD is the agreed wording. Any template file that is missing is written
from it when the server starts. If an edited template is broken, the standard
wording is sent instead and the problem is written to error.log.
"""

import logging
import os
from string import Template

log = logging.getLogger("club")

PLACEHOLDERS = (
    "name", "trip_title", "starts_at", "old_starts_at", "meeting_point",
    "link", "position", "reason", "member_name", "news",
)

STANDARD = {
    "login": """Subject: Your login link for the walking club trips service

Hello $name,

Use this link to log in to the club's trips service:

$link

The link can be used more than once, and asking for a new one does not stop
this one working. If you did not ask for a link, you can ignore this email.
""",
    "welcome": """Subject: Welcome to the walking club trips service

Hello $name,

You have been added to the club's trips service. There you can sign up for
trips, drop out, and join a waiting list when a trip is full.

To log in, go to the login page and ask for a login link. It will be emailed
to this address.
""",
    "going": """Subject: You're going on $trip_title

Hello $name,

You have a place on $trip_title.

When: $starts_at
Meeting point: $meeting_point

If you can no longer come, please drop out as early as you can, so that
someone on the waiting list can go. Log in and use the drop-out button on the
trip page.
""",
    "waiting": """Subject: You're on the waiting list for $trip_title

Hello $name,

$trip_title is full, so you are on the waiting list, at position $position.

When: $starts_at

If a place comes free you will be emailed. There is nothing to do until then.
""",
    "guest_added": """Subject: Guest added to your booking for $trip_title

Hello $name,

Your guest has been added to your booking for $trip_title, which starts
$starts_at.

You can take your guest off the booking at any time before the trip starts.
""",
    "guest_removed": """Subject: Guest removed from your booking for $trip_title

Hello $name,

Your guest has been taken off your booking for $trip_title, which starts
$starts_at. Your own place is unchanged.
""",
    "dropped_out": """Subject: You have dropped out of $trip_title

Hello $name,

You are no longer booked on $trip_title, which starts $starts_at.

If this was a mistake, sign up again from the trip page, or reply to this
email and the organisers will help.
""",
    "reminder": """Subject: Reminder: $trip_title on $starts_at

Hello $name,

This is a reminder that you have a place on $trip_title.

When: $starts_at
Meeting point: $meeting_point

If you can no longer come, please drop out now, so that someone on the
waiting list can take your place. Log in and use the drop-out button on the
trip page. If you cannot get online, reply to this email and the organisers
will take you off the trip.
""",
    "promoted": """Subject: You now have a place on $trip_title

Hello $name,

A place has come free, and you now have a place on $trip_title.

When: $starts_at
Meeting point: $meeting_point

If you can no longer come, please drop out as early as you can. Log in and use
the drop-out button on the trip page.
""",
    "place_offered": """Subject: A place is free on $trip_title

Hello $name,

A place has come free on $trip_title, which starts $starts_at. The trip is
close, so the place is offered to people on the waiting list. It goes to the
first person to accept it.

To take it, log in and accept the place on the trip page. If it has already
been taken, you will be told.
""",
    "place_taken": """Subject: The free place on $trip_title has gone

Hello $name,

The free place on $trip_title, which starts $starts_at, has been taken. You
are still on the waiting list, and you will be emailed if another place comes
free.
""",
    "time_changed": """Subject: The time of $trip_title has changed

Hello $name,

$trip_title was due to start at $old_starts_at. It now starts at $starts_at.

You keep your place on the trip, or your position on the waiting list.
""",
    "cancelled": """Subject: $trip_title has been cancelled

Hello $name,

Sorry, $trip_title, which was due to start at $starts_at, has been cancelled.
$reason
""",
    "contact_news": """Subject: Trip news: $trip_title

$news

Trip: $trip_title, which starts $starts_at.

Reply to this email to reach the other organisers of this trip.
""",
    "empty_place": """Subject: Places still free on $trip_title

$news

The trip starts $starts_at. You may want to phone round the waiting list.

Reply to this email to reach the other organisers of this trip.
""",
}


class Wording:
    """Reads the templates folder and fills in the placeholders."""

    def __init__(self, folder):
        self._folder = folder

    def ensure_files(self):
        """Write any missing template file from the standard wording."""
        try:
            os.makedirs(self._folder, exist_ok=True)
            for kind, text in STANDARD.items():
                path = self._path(kind)
                if not os.path.exists(path):
                    with open(path, "w", encoding="utf-8") as handle:
                        handle.write(text)
        except OSError as exc:
            log.error("The templates folder could not be set up (%s); standard wording will be used", exc)

    def render(self, kind, values):
        """Return (subject, body) for a kind of email, filled in from values."""
        try:
            with open(self._path(kind), encoding="utf-8") as handle:
                return _fill(handle.read(), values)
        except (OSError, ValueError, KeyError) as exc:
            log.error("Template %s.txt cannot be used (%s); the standard wording was sent instead",
                      kind, exc)
        return _fill(STANDARD[kind], values)

    def _path(self, kind):
        return os.path.join(self._folder, f"{kind}.txt")


def _fill(text, values):
    first, _, rest = text.partition("\n")
    if not first.startswith("Subject:"):
        raise ValueError("the first line must start with 'Subject:'")
    subject = first[len("Subject:"):].strip()
    if not subject:
        raise ValueError("the subject is empty")
    body = rest.lstrip("\r\n")
    return Template(subject).substitute(values), Template(body).substitute(values)
