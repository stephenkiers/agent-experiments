"""Email wording. templates/<kind>.txt is the editable copy; DEFAULTS is the fallback.

A file starts "Subject: ..." and the rest is the body. {placeholders} are filled in.
"""
import logging
import re
from pathlib import Path

log = logging.getLogger("club")

PLACEHOLDERS = {"name", "title", "starts_at", "status", "position", "guest_name",
                "link", "dropout_instructions"}

_SIGN_OFF = "\n\nThe walking club\n"


def _default(subject, text):
    return subject, "Hello {name},\n\n" + text + _SIGN_OFF


DEFAULTS = {
    "login": _default("Your login link",
                      "Use this link to log in:\n\n{link}\n\nIf you did not ask for it, ignore this email."),
    "reminder": _default("Reminder: {title}, {starts_at}",
                         "You have a place on {title}, starting {starts_at}.\n\n{dropout_instructions}"),
    "signup": _default("You have a place on {title}",
                       "You have a place on {title}, starting {starts_at}. {guest_name}\n\n{dropout_instructions}"),
    "waiting": _default("Waiting list: {title}",
                        "You are on the waiting list for {title}, starting {starts_at}. "
                        "Your position is {position}. {guest_name}\n\n{dropout_instructions}"),
    "promoted": _default("A place for you on {title}",
                         "You now have a place on {title}, starting {starts_at}. {guest_name}\n\n"
                         "{dropout_instructions}"),
    "offer": _default("A place is free on {title}",
                      "A place has come free on {title}, starting {starts_at}. It goes to the first "
                      "person on the waiting list to accept it, so open the trip and choose Accept "
                      "if you can come.\n\n{dropout_instructions}"),
    "dropout": _default("You are no longer on {title}",
                        "You have been taken off {title}, starting {starts_at}. If that is not what "
                        "you expected, reply to this email."),
    "guest": _default("Your guest on {title}",
                      "Your booking for {title}, starting {starts_at}, has changed. {status} {guest_name}"),
    "time_changed": _default("New time for {title}: {starts_at}",
                             "{title} now starts {starts_at}. {status}\n\n{dropout_instructions}"),
    "cancelled": _default("Cancelled: {title}, {starts_at}",
                          "{title}, due to start {starts_at}, has been cancelled."),
    "contact_notice": _default("{title}: {member_name} {status}",
                               "{member_name} {status} for {title}, starting {starts_at}. "
                               "You may want to phone anyone who does not read email."),
}


def _allowed(kind):
    return PLACEHOLDERS | ({"member_name"} if kind == "contact_notice" else set())


def _problem(kind, subject, body):
    text = subject + "\n" + body
    unknown = set(re.findall(r"\{(\w*)\}", text)) - _allowed(kind)
    if unknown:
        return "unknown placeholder " + ", ".join("{%s}" % name for name in sorted(unknown))
    if re.search(r"[{}]", re.sub(r"\{\w+\}", "", text)):
        return "a { or } that is not part of a placeholder"
    if kind == "login" and "{link}" not in body:
        return "no {link} in the body"
    return None


def _read(folder, kind):
    path = Path(folder) / f"{kind}.txt"
    try:
        first, _, body = path.read_text(encoding="utf-8-sig").partition("\n")
    except (OSError, UnicodeError) as error:
        log.warning("%s cannot be read, using the standard wording: %s", path.name, error)
        return DEFAULTS[kind]
    subject = first[len("Subject:"):].strip() if first.startswith("Subject:") else ""
    body = body.lstrip("\n")
    problem = _problem(kind, subject, body) if subject and body.strip() else \
        "it needs a 'Subject:' first line and a body"
    if problem:
        log.warning("%s has %s, using the standard wording", path.name, problem)
        return DEFAULTS[kind]
    return subject, body


class Templates:
    def __init__(self, folder):
        self._wording = {kind: _read(folder, kind) for kind in DEFAULTS}

    def render(self, kind, values):
        def fill(text):
            return re.sub(r"\{(\w+)\}", lambda m: str(values.get(m.group(1), "")), text)

        subject, body = self._wording[kind]
        return fill(subject), fill(body)
