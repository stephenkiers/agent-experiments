"""Email wording: ``templates/<kind>.txt``, with built-in fallbacks.

A template file's first line is ``Subject: ...``; the rest is the body. Both
may use the placeholders in ``PLACEHOLDERS`` written in braces, e.g. ``{name}``
(write ``{{`` or ``}}`` for a literal brace). A placeholder a mail does not
supply comes out blank.

Templates are read once at start-up, so reworded mail takes effect after a
restart (plan item 49). If a file is broken (no Subject line, an unknown or
badly written placeholder, unreadable), the built-in wording below is used
instead and the problem is written to the log (plan item 50).
"""

import logging
import os
import string

log = logging.getLogger(__name__)

PLACEHOLDERS = (
    "name",
    "title",
    "starts_at",
    "status",
    "position",
    "guest_name",
    "link",
    "dropout_instructions",
    "member_name",
)

# Built-in wording for every kind of mail. The files shipped in templates/
# start out identical to these.
BUILT_IN = {
    "login": (
        "Your login link for the walking club",
        "Hello {name},\n\n"
        "Here is your link to log in to the walking club trips:\n\n"
        "{link}\n\n"
        "You can use it more than once until it expires. If you did not ask for it, you can ignore this email.\n",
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
        "{title} ({starts_at}) is full, so you are on the waiting list at position {position}.\n"
        "We will email you if a place comes up.\n",
    ),
    "promoted": (
        "A place has come up for you on {title}",
        "Hello {name},\n\n"
        "Good news: a place came up and you now have a place on {title}, starting {starts_at}.\n\n"
        "{dropout_instructions}\n",
    ),
    "offer": (
        "A place is free on {title}",
        "Hello {name},\n\n"
        "A place has come free on {title}, starting {starts_at}.\n"
        "Because the trip is close, the place goes to the first person on the waiting list to accept it.\n"
        "Log in and accept the place if you would like it.\n",
    ),
    "dropout": (
        "You are no longer on {title}",
        "Hello {name},\n\n"
        "You are no longer signed up for {title} ({starts_at}).\n",
    ),
    "guest": (
        "Your guest on {title}",
        "Hello {name},\n\n"
        "Your booking on {title} ({starts_at}) has changed. Guest: {guest_name}. Your status: {status}.\n",
    ),
    "time_changed": (
        "New time for {title}",
        "Hello {name},\n\n"
        "{title} now starts {starts_at}. You keep your place or your spot on the waiting list.\n",
    ),
    "cancelled": (
        "Cancelled: {title}",
        "Hello {name},\n\n"
        "Sorry, {title} ({starts_at}) has been cancelled.\n",
    ),
    "contact_notice": (
        "Change on {title}",
        "Hello {name},\n\n"
        "{member_name} is now: {status} on {title} ({starts_at}).\n"
        "The trip is close, so they may need a phone call.\n",
    ),
}

KINDS = tuple(BUILT_IN)

SAMPLE_VALUES = {p: f"<{p}>" for p in PLACEHOLDERS}


class TemplateProblem(Exception):
    pass


class _Blank(dict):
    """Known placeholders the caller did not supply come out blank."""

    def __missing__(self, key):
        if key in PLACEHOLDERS:
            return ""
        raise KeyError(key)


def _check_fields(text):
    for _, field, spec, conversion in string.Formatter().parse(text):
        if field is None:
            continue
        if field not in PLACEHOLDERS:
            raise TemplateProblem(f"unknown placeholder {{{field}}}")
        if spec or conversion:
            raise TemplateProblem(f"placeholder {{{field}}} must be written plainly")


def render_text(text, values):
    return text.format_map(_Blank(values))


def parse_template(text):
    """Split file text into (subject, body) and check it; raise TemplateProblem."""
    first, _, rest = text.partition("\n")
    first = first.lstrip("\ufeff").strip()
    if not first.lower().startswith("subject:"):
        raise TemplateProblem("first line must start with 'Subject:'")
    subject = first[len("subject:"):].strip()
    if not subject:
        raise TemplateProblem("the Subject line is empty")
    body = rest.lstrip("\n").rstrip() + "\n"
    if not body.strip():
        raise TemplateProblem("the body is empty")
    for part in (subject, body):
        try:
            _check_fields(part)
            render_text(part, SAMPLE_VALUES)
        except TemplateProblem:
            raise
        except (ValueError, KeyError, IndexError) as exc:
            raise TemplateProblem(f"badly written braces: {exc}") from None
    return subject, body


class Templates:
    def __init__(self, directory):
        self.directory = directory
        self._wording = dict(BUILT_IN)
        self.problems = {}
        self._load()

    def _load(self):
        for kind in KINDS:
            path = os.path.join(self.directory, f"{kind}.txt")
            try:
                with open(path, encoding="utf-8") as f:
                    text = f.read()
            except FileNotFoundError:
                continue
            except (OSError, UnicodeDecodeError) as exc:
                self._problem(kind, path, f"cannot read it: {exc}")
                continue
            try:
                self._wording[kind] = parse_template(text)
            except TemplateProblem as exc:
                self._problem(kind, path, str(exc))
        if os.path.isdir(self.directory):
            for entry in sorted(os.listdir(self.directory)):
                if entry.endswith(".txt") and entry[:-4] not in BUILT_IN:
                    log.warning("mail template %s is not a known kind of mail and is ignored", entry)

    def _problem(self, kind, path, reason):
        self.problems[kind] = reason
        log.error("mail template %s is broken (%s); using the standard wording instead", path, reason)

    def render(self, kind, values):
        """Return (subject, body) for a kind of mail."""
        if kind not in BUILT_IN:
            raise ValueError(f"unknown kind of mail {kind!r}")
        subject, body = self._wording[kind]
        try:
            return _one_line(render_text(subject, values)), render_text(body, values)
        except (ValueError, KeyError, IndexError) as exc:
            log.error("mail template %s failed to render (%s); using the standard wording", kind, exc)
            subject, body = BUILT_IN[kind]
            return _one_line(render_text(subject, values)), render_text(body, values)


def _one_line(text):
    return " ".join(text.split())
