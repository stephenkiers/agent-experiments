"""Email wording.

The secretary edits the files in templates/. The text below is the original,
sent if a file is missing or broken, so that the email still goes.
"""

import logging
import os
import re

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")

ORIGINALS = {
    "login": """Subject: Your login link

Hello {name},

Use this link to log in:

{link}

It works for {link_days} days. If you didn't ask for it, you can ignore this email.
""",
    "welcome": """Subject: Welcome to the walking club sign-ups

Hello {name},

You have been added to the club's trip sign-ups.

To log in, go to {login_page} and ask for a login link using this email address.
""",
    "going": """Subject: You have a place on {title}

Hello {name},

You have a place on {title}, on {starts_at}.
{guest_line}
{organiser_note}
If you can't come, please drop out so that someone else can have the place.
""",
    "waiting": """Subject: You are on the waiting list for {title}

Hello {name},

You are on the waiting list for {title}, on {starts_at}. You are number {position}.
{guest_line}
{organiser_note}
We will email you if a place comes free.
""",
    "dropped": """Subject: You are no longer signed up for {title}

Hello {name},

You are no longer signed up for {title}, on {starts_at}.
{organiser_note}
""",
    "free_place": """Subject: A place is free on {title} - first to accept gets it

Hello {name},

A place has come free on {title}, on {starts_at}. Places free: {free_places}.

Everyone on the waiting list has been told, and the first to accept gets it.
To accept, log in at {login_page} and accept the place on this trip.
{guest_line}
""",
    "time_changed": """Subject: New time for {title}

Hello {name},

The time of {title} has changed.

Was: {old_starts_at}
Now: {starts_at}

You keep your place, or your spot on the waiting list. If you can no longer come,
log in at {login_page} and drop out.
""",
    "cancelled": """Subject: Cancelled: {title}

Hello {name},

{title}, on {starts_at}, has been cancelled.
{reason_line}
""",
    "reminder": """Subject: Reminder: {title}

Hello {name},

This is a reminder that you have a place on {title}, on {starts_at}.
{guest_line}
If you can't come, please drop out so that someone else can have the place:
log in at {login_page} and drop out of this trip, or reply to this email and
an organiser will do it for you.
""",
    "late_dropout": """Subject: Late drop-out: {title}

Hello {name},

{dropped_name} has dropped out of {title}, on {starts_at}.
People on the waiting list: {waiting_count}.

They have been emailed about any free place, but you may want to phone them.
""",
}

# A reworded file without these is no use, so the original is sent instead.
REQUIRED = {"login": {"link"}}

_PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")


def _split(template, values, kind):
    """(subject, body), or ValueError if the template is broken."""
    first, _, rest = template.partition("\n")
    blank, _, body = rest.partition("\n")
    if not first.startswith("Subject:") or not first[8:].strip() or blank.strip() or not body.strip():
        raise ValueError("needs a 'Subject:' line, a blank line, then the message")
    used = set(_PLACEHOLDER.findall(template))
    if used - set(values):
        raise ValueError("unknown placeholder: " + ", ".join(sorted(used - set(values))))
    if REQUIRED.get(kind, set()) - used:
        raise ValueError("missing {" + "}, {".join(sorted(REQUIRED[kind])) + "}")
    leftover = _PLACEHOLDER.sub("", template)
    if "{" in leftover or "}" in leftover:
        raise ValueError("unmatched { or }")

    def fill(text):
        return _PLACEHOLDER.sub(lambda match: str(values[match[1]]), text)

    body = re.sub(r"\n{3,}", "\n\n", fill(body))  # empty optional lines
    return fill(first[8:].strip()), body.strip() + "\n"


class Wording:
    """Looks in DATA_DIR/templates (wording brought over by an import), then templates/."""

    def __init__(self, data_dir):
        self.imported_dir = os.path.join(data_dir, "templates")

    def source(self, kind):
        """The text of the file in use, or None if there isn't a readable one."""
        for folder in (self.imported_dir, TEMPLATE_DIR):
            path = os.path.join(folder, kind + ".txt")
            try:
                with open(path, encoding="utf-8-sig") as handle:
                    return handle.read()
            except FileNotFoundError:
                continue
            except (OSError, UnicodeError) as error:
                logging.warning("Can't read %s (%s); using the original wording", path, error)
                return None
        return None

    def render(self, kind, values):
        """Read afresh each time, so changes apply from the next email."""
        source = self.source(kind)
        if source is not None:
            try:
                return _split(source, values, kind)
            except ValueError as error:
                logging.warning("Template %s.txt is broken (%s); using the original", kind, error)
        return _split(ORIGINALS[kind], values, kind)
