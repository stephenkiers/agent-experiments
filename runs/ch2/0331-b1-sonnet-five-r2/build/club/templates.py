"""Email wording: templates/<kind>.txt, with built-in wording as the fallback.

A file is "Subject: ..." on the first line, then the body. Files are read at
start-up. A missing or broken one is logged and the built-in wording used.
"""
import logging
import os
import string

log = logging.getLogger(__name__)

DIRECTORY = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")

PLACEHOLDERS = {"name", "title", "starts_at", "status", "position", "guest_name", "link",
                "dropout_instructions"}
EXTRA = {"contact_notice": {"member_name"}}
# Wording without these would leave out something the reader must have.
REQUIRED = {"login": {"link"}, "reminder": {"dropout_instructions"}}


def _default(subject, body):
    return subject, f"Hello {{name}},\n\n{body}\n"


DEFAULTS = {
    "login": _default(
        "Your login link",
        "Use this link to log in:\n\n{link}\n\nIf you did not ask for it, you can ignore this email."),
    "reminder": _default(
        "Reminder: {title}",
        "You have a place on {title}, {starts_at}.\n\n{dropout_instructions}"),
    "signup": _default(
        "You have a place: {title}",
        "You have a place on {title}, {starts_at}."),
    "waiting": _default(
        "You are on the waiting list: {title}",
        "You are on the waiting list for {title}, {starts_at}. Your position is {position}."),
    "promoted": _default(
        "A place has come up: {title}",
        "A place came free and it is now yours: {title}, {starts_at}."),
    "offer": _default(
        "Place free, first to accept gets it: {title}",
        "A place is free on {title}, {starts_at}. The first person waiting to accept it gets it."),
    "dropout": _default(
        "You are no longer booked: {title}",
        "You have been taken off {title}, {starts_at}."),
    "guest": _default(
        "Your guest booking has changed: {title}",
        "Your booking for {title}, {starts_at}, has changed.\nYour status: {status}\nGuest: {guest_name}"),
    "time_changed": _default(
        "New time: {title}",
        "{title} is now {starts_at}. Your booking stays as it was."),
    "cancelled": _default(
        "Cancelled: {title}",
        "{title}, {starts_at}, has been cancelled."),
    "contact_notice": _default(
        "{title}: {member_name} {status}",
        "{member_name} {status}: {title}, {starts_at}.\nYou may want to phone people about this."),
}


def _fields(text):
    """Placeholder names in the text. Raises ValueError on anything fancier."""
    found = set()
    for _, field, spec, conversion in string.Formatter().parse(text):
        if field is None:
            continue
        if spec or conversion:
            raise ValueError("placeholders must be plain, like {name}")
        found.add(field)
    return found


def _read(path, kind):
    with open(path, encoding="utf-8-sig") as f:
        first, _, body = f.read().replace("\r\n", "\n").partition("\n")
    if not first.startswith("Subject:"):
        raise ValueError('the first line must start with "Subject:"')
    subject = first[len("Subject:"):].strip()
    body = body.lstrip("\n")
    if not subject or not body.strip():
        raise ValueError("the subject or the body is empty")
    used = _fields(subject) | _fields(body)
    unknown = used - PLACEHOLDERS - EXTRA.get(kind, set())
    if unknown:
        raise ValueError("unknown placeholder " + ", ".join("{%s}" % name for name in sorted(unknown)))
    missing = REQUIRED.get(kind, set()) - _fields(body)
    if missing:
        raise ValueError("the body must contain " + ", ".join("{%s}" % name for name in sorted(missing)))
    return subject, body


def load(directory=DIRECTORY):
    """Return {kind: (subject, body)} for every kind."""
    wording = {}
    for kind, default in DEFAULTS.items():
        path = os.path.join(directory, kind + ".txt")
        try:
            wording[kind] = _read(path, kind)
        except (OSError, ValueError) as e:
            log.error("email template %s is broken, using the standard wording: %s", path, e)
            wording[kind] = default
    return wording


def render(wording, kind, values):
    """Fill in one template; a placeholder with no value becomes empty."""
    subject, body = wording[kind]
    filled = dict.fromkeys(PLACEHOLDERS | EXTRA.get(kind, set()), "")
    filled.update((name, str(value)) for name, value in values.items() if value is not None)
    # A title with a line break in it must not break the subject line.
    return " ".join(subject.format_map(filled).split()), body.format_map(filled)
