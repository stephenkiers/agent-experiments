"""The wording of each email.

templates/<kind>.txt holds what the club has written; the STANDARD text below is
used instead if a file is missing or broken.
"""
import logging
import os
import string

PLACEHOLDERS = {"name", "title", "starts_at", "status", "position", "guest_name",
                "link", "dropout_instructions"}
CONTACT_ONLY = {"member_name"}          # only in contact_notice
REQUIRED = {"login": {"link"}}

STANDARD = {
    "login": ("Your link to sign in",
              "Hello {name},\n\nUse this link to sign in:\n\n{link}\n\n"
              "If you didn't ask for it, you can ignore this email."),
    "signup": ("You're going: {title}",
               "Hello {name},\n\nYou are {status} on {title}, {starts_at}.\n\n"
               "{dropout_instructions}"),
    "waiting": ("Waiting list: {title}",
                "Hello {name},\n\nYou are {status} for {title}, {starts_at}.\n"
                "Your position is {position}. We will email you if a place comes up.\n\n"
                "{dropout_instructions}"),
    "promoted": ("A place for you: {title}",
                 "Hello {name},\n\nA place came free and it is yours. You are now {status} "
                 "on {title}, {starts_at}.\n\n{dropout_instructions}"),
    "offer": ("Place available: {title}",
              "Hello {name},\n\nA place has come free on {title}, {starts_at}. It is not given "
              "out automatically this close to the trip: the first person on the waiting list "
              "to accept gets it.\n\nTo take it, sign in and accept the place, or reply to this "
              "email and an organiser can help."),
    "dropout": ("You've dropped out: {title}",
                "Hello {name},\n\nYou are {status}: {title}, {starts_at}.\n\n"
                "If this is a mistake, sign up again or reply to this email."),
    "guest": ("Your booking has changed: {title}",
              "Hello {name},\n\nYour guest booking has changed. You are now {status} for "
              "{title}, {starts_at}."),
    "reminder": ("Reminder: {title}",
                 "Hello {name},\n\nA reminder that you are {status} on {title}, {starts_at}.\n\n"
                 "{dropout_instructions}"),
    "time_changed": ("New time: {title}",
                     "Hello {name},\n\n{title} has a new time: {starts_at}.\n"
                     "You are still {status}.\n\n{dropout_instructions}"),
    "cancelled": ("Cancelled: {title}",
                  "Hello {name},\n\nSorry, {title} on {starts_at} has been cancelled."),
    "contact_notice": ("Late change: {title}",
                       "Hello {name},\n\n{member_name} has {status} {title}, {starts_at}.\n\n"
                       "It is close to the trip, so you may want to phone people."),
}


def check(kind, subject, body):
    """Raise ValueError if this wording can't be used for this kind of mail."""
    allowed = PLACEHOLDERS | (CONTACT_ONLY if kind == "contact_notice" else set())
    used = set()
    for _, field, spec, conversion in string.Formatter().parse(subject + "\n" + body):
        if field is None:
            continue
        if field not in allowed or spec or conversion:
            raise ValueError(f"unknown placeholder {{{field}}}")
        used.add(field)
    missing = REQUIRED.get(kind, set()) - used
    if missing:
        raise ValueError(f"the placeholder {{{missing.pop()}}} is needed")
    if not subject.strip() or not body.strip():
        raise ValueError("the subject or the message is empty")


def read_template(path, kind):
    with open(path, encoding="utf-8-sig") as handle:
        first, *rest = handle.read().splitlines() or [""]
    if not first.startswith("Subject:"):
        raise ValueError("the first line must start with 'Subject:'")
    subject = first[len("Subject:"):].strip()
    body = "\n".join(rest).strip("\n")
    check(kind, subject, body)
    return subject, body


class Wording:
    def __init__(self, folder):
        self._templates = dict(STANDARD)
        for kind in STANDARD:
            path = os.path.join(folder, f"{kind}.txt")
            try:
                self._templates[kind] = read_template(path, kind)
            except (OSError, ValueError) as error:
                logging.warning("Using the standard wording for %r: %s: %s", kind, path, error)

    def render(self, kind, values):
        """(subject, body) for this kind of mail; placeholders without a value are blank."""
        allowed = PLACEHOLDERS | CONTACT_ONLY
        filled = {name: values.get(name, "") for name in allowed}
        subject, body = self._templates[kind]
        return " ".join(subject.format_map(filled).split()), body.format_map(filled)
