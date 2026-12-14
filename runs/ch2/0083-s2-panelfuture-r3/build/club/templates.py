"""Email wording.

Each kind of mail is a text file in templates/ (first line "Subject: ...", a
blank line, then the message). The wording below is the standard one, used if a
file is missing or an edit has broken it.
"""
import logging
import os
import string

SIGN_OFF = "\n\n$club"

STANDARD = {
    "login": ("Your login link for $club",
              "Hello $name,\n\nUse this link to log in:\n\n$link\n\n"
              "It works for $days days. If you did not ask for it, you can ignore this email."),
    "welcome": ("Welcome to $club",
                "Hello $name,\n\nYou have been added to $club. To log in, go to $site and ask "
                "for a login link using this email address."),
    "signup_going": ("You have a place: $trip",
                     "Hello $name,\n\nYou have a place on $trip, $when.$guest_line$note"),
    "signup_waiting": ("You are on the waiting list: $trip",
                       "Hello $name,\n\n$trip, $when, is full. You are number $position on the "
                       "waiting list.$guest_line$note"),
    "booking_changed": ("Your booking has changed: $trip",
                        "Hello $name,\n\nYour booking for $trip, $when, has changed. "
                        "$status_line$guest_line$note"),
    "dropped_out": ("You are no longer signed up: $trip",
                    "Hello $name,\n\nYou are no longer signed up for $trip, $when.$note"),
    "promoted": ("A place for you: $trip",
                 "Hello $name,\n\nA place has come free and you now have it: $trip, $when."
                 "$guest_line\n\n$how_to_drop_out"),
    "place_offer": ("A place is free: $trip",
                    "Hello $name,\n\nA place has come free on $trip, $when. It is close to the "
                    "trip, so the first person on the waiting list to accept gets it.\n\n"
                    "To accept, log in at $site and choose to accept the place.$guest_line"),
    "reminder": ("Reminder: $trip, $when",
                 "Hello $name,\n\nThis is a reminder that you have a place on $trip, $when."
                 "$guest_line\n\n$how_to_drop_out"),
    "trip_moved": ("New time: $trip",
                   "Hello $name,\n\n$trip has moved.\n\nIt was: $old_when\nIt is now: $when\n\n"
                   "You keep your place or your spot on the waiting list. If you cannot make "
                   "the new time, please drop out.\n\n$how_to_drop_out"),
    "trip_cancelled": ("Cancelled: $trip",
                       "Hello $name,\n\n$trip, $when, has been cancelled.$reason_line"),
    "organiser_notice": ("Late change: $trip",
                         "Hello $name,\n\n$member_name (phone: $member_phone) $what "
                         "$trip, $when. You may want to phone people."),
}
STANDARD = {kind: (subject, body + SIGN_OFF) for kind, (subject, body) in STANDARD.items()}

# Placeholders a reworded file must keep, or the email would be useless.
REQUIRED = {"login": ["link"]}


def file_text(kind):
    """The standard wording in the form of a template file."""
    subject, body = STANDARD[kind]
    return f"Subject: {subject}\n\n{body}\n"


class Templates:
    def __init__(self, shipped_dir, data_dir):
        self.shipped_dir = shipped_dir
        self.override_dir = os.path.join(data_dir, "templates")  # filled by an import

    def path(self, kind):
        override = os.path.join(self.override_dir, f"{kind}.txt")
        if os.path.exists(override):
            return override
        return os.path.join(self.shipped_dir, f"{kind}.txt")

    def source(self, kind):
        """The file in use, or None if it cannot be read."""
        try:
            with open(self.path(kind), encoding="utf-8-sig") as handle:
                return handle.read()
        except (OSError, UnicodeError):
            return None

    def render(self, kind, values):
        """Return (subject, body). Read each time, so edits apply at once."""
        try:
            text = self.source(kind)
            if text is None:
                raise ValueError("the file is missing or is not UTF-8 text")
            first, _, rest = text.replace("\r\n", "\n").partition("\n")
            if not first.lower().startswith("subject:") or not rest.strip():
                raise ValueError("it needs a 'Subject:' first line followed by a message")
            for name in REQUIRED.get(kind, []):
                if f"${name}" not in rest and f"${{{name}}}" not in rest:
                    raise ValueError(f"the message must include ${name}")
            subject = string.Template(first[len("subject:"):].strip()).substitute(values)
            body = string.Template(rest.strip("\n")).substitute(values)
        except (ValueError, KeyError) as problem:
            logging.error("Wording file %s is unusable (%s); sent the standard wording",
                          self.path(kind), problem)
            subject, body = (string.Template(part).substitute(values) for part in STANDARD[kind])
        return subject, body + "\n"
