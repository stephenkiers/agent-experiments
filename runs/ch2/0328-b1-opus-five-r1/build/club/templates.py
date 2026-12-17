"""Email wording.

Each kind of email has its own file, ``templates/<kind>.txt``, which the club
secretary may reword.  The first line is ``Subject: ...``; everything after it
(less one blank line) is the body.  Placeholders in braces, such as
``{title}``, are filled in when the email is written; ``{{`` and ``}}`` give
literal braces.  Only the names in ``PLACEHOLDERS`` may be used.

The files are read once at start-up.  If one is missing or broken (no
Subject line, an unknown placeholder, unbalanced braces) the built-in wording
below is used instead and the problem is written to the running log.
"""

import logging
import os
import string

log = logging.getLogger(__name__)

PLACEHOLDERS = frozenset({
    "name",                  # the recipient's name
    "title",                 # the trip's title
    "starts_at",             # the trip's start, in club time
    "status",                # the recipient's booking, in words
    "position",              # place in the waiting list
    "guest_name",
    "link",                  # login link
    "dropout_instructions",
    "member_name",           # contact_notice only: the member the news is about
})

BUILT_IN = {
    "login": (
        "Your walking club login link",
        "Hello {name},\n\n"
        "Use this link to log in to the walking club:\n\n"
        "{link}\n\n"
        "You can use it more than once until it expires. If you did not ask for it, "
        "you can ignore this email.\n",
    ),
    "reminder": (
        "Reminder: {title} on {starts_at}",
        "Hello {name},\n\n"
        "This is a reminder that you have a place on {title}, starting {starts_at}.\n\n"
        "{dropout_instructions}\n",
    ),
    "signup": (
        "You have a place on {title}",
        "Hello {name},\n\n"
        "You have a place on {title}, starting {starts_at}.\n\n"
        "{dropout_instructions}\n",
    ),
    "waiting": (
        "You are on the waiting list for {title}",
        "Hello {name},\n\n"
        "{title}, starting {starts_at}, is full, so you are on the waiting list at "
        "position {position}. We will email you if a place comes up.\n",
    ),
    "promoted": (
        "A place has come up for you on {title}",
        "Hello {name},\n\n"
        "Good news: a place has come up and it is yours. You now have a place on "
        "{title}, starting {starts_at}.\n\n"
        "{dropout_instructions}\n",
    ),
    "offer": (
        "A place is free on {title}",
        "Hello {name},\n\n"
        "A place has come free on {title}, starting {starts_at}. Because the trip is "
        "soon, it goes to the first person on the waiting list to accept it. If you "
        "want it, accept it now.\n",
    ),
    "dropout": (
        "You are no longer on {title}",
        "Hello {name},\n\n"
        "You are no longer booked on {title}, starting {starts_at}.\n",
    ),
    "guest": (
        "Your guest on {title}",
        "Hello {name},\n\n"
        "Your booking on {title}, starting {starts_at}, has changed. {status}\n",
    ),
    "time_changed": (
        "New start time for {title}",
        "Hello {name},\n\n"
        "{title} now starts {starts_at}. {status}\n",
    ),
    "cancelled": (
        "{title} has been cancelled",
        "Hello {name},\n\n"
        "{title}, which was to start {starts_at}, has been cancelled.\n",
    ),
    "contact_notice": (
        "Change on {title}",
        "Hello {name},\n\n"
        "{member_name}: {status}\n\n"
        "{title} starts {starts_at}. You may want to phone people who could use the place.\n",
    ),
}


class TemplateProblem(ValueError):
    pass


def _check_placeholders(text):
    for _, field, spec, conversion in string.Formatter().parse(text):
        if field is None:
            continue
        if field not in PLACEHOLDERS:
            raise TemplateProblem(f"unknown placeholder {{{field}}}")
        if spec or conversion:
            raise TemplateProblem(f"placeholder {{{field}}} must be written plainly")


def parse(text):
    """Split template file text into (subject, body), checking it.  Raises TemplateProblem."""
    first, _, rest = text.partition("\n")
    if not first.lower().startswith("subject:"):
        raise TemplateProblem("the first line must start with 'Subject:'")
    subject = first[len("subject:"):].strip()
    if not subject:
        raise TemplateProblem("the subject is empty")
    body = rest[1:] if rest.startswith("\n") else rest
    if not body.strip():
        raise TemplateProblem("the body is empty")
    try:
        _check_placeholders(subject)
        _check_placeholders(body)
    except ValueError as error:  # also catches unbalanced braces
        raise TemplateProblem(str(error))
    return subject, body


def file_text(subject, body):
    return f"Subject: {subject}\n\n{body}"


class _Values(dict):
    def __missing__(self, key):
        return ""


def fill(text, values):
    return text.format_map(_Values({key: "" if value is None else value
                                    for key, value in values.items()}))


class Templates:
    def __init__(self, folder):
        self.folder = folder
        self._wording = {}
        for kind in BUILT_IN:
            self._wording[kind] = self._load(kind)

    def _load(self, kind):
        path = os.path.join(self.folder, f"{kind}.txt")
        try:
            with open(path, encoding="utf-8") as handle:
                return parse(handle.read())
        except FileNotFoundError:
            log.warning("Email template %s is missing; using the standard wording.", path)
        except (OSError, UnicodeError, TemplateProblem) as error:
            log.error("Email template %s is broken (%s); using the standard wording.", path, error)
        return BUILT_IN[kind]

    def render(self, kind, values):
        """Return (subject, body) for an email of ``kind`` filled with ``values``."""
        if kind not in BUILT_IN:
            raise KeyError(f"no email wording for kind {kind!r}")
        subject, body = self._wording[kind]
        try:
            return fill(subject, values).strip(), fill(body, values)
        except (ValueError, KeyError, IndexError) as error:
            log.error("Email template %s.txt could not be filled (%s); using the standard wording.",
                      kind, error)
            subject, body = BUILT_IN[kind]
            return fill(subject, values).strip(), fill(body, values)
