"""Email wording: templates/<kind>.txt, first line 'Subject: ...', then the body.

The secretary edits these files. A file that is missing or broken never stops
mail: the wording below is used instead and the problem is logged. Files are read
once, at start-up.

To add a kind, add it to BUILT_IN and add the matching file.
"""

import logging
import os
import string

log = logging.getLogger(__name__)

# What a template may use. What the caller does not supply is left blank.
PLACEHOLDERS = ("name", "title", "starts_at", "status", "position", "guest_name",
                "link", "dropout_instructions")
EXTRA_PLACEHOLDERS = {"contact_notice": ("member_name",)}
# Without these a mail of this kind is useless.
REQUIRED = {"login": ("link",)}

DEFAULTS = {
    "dropout_instructions":
        "If you can't come, please drop out from this trip so someone else can have "
        "the place, or reply to this email and an organiser will do it for you.",
}

# kind: (subject, body)
BUILT_IN = {
    "login": (
        "Your login link",
        "Hello {name},\n\nUse this link to log in:\n\n{link}\n\n"
        "If you didn't ask for it, you can ignore this email.\n"),
    "reminder": (
        "Reminder: {title}",
        "Hello {name},\n\nA reminder that you have a place on {title}, "
        "{starts_at}.\n\n{dropout_instructions}\n"),
    "signup": (
        "You have a place: {title}",
        "Hello {name},\n\nYou have a place on {title}, {starts_at}.\n\n"
        "{dropout_instructions}\n"),
    "waiting": (
        "You are on the waiting list: {title}",
        "Hello {name},\n\nThere is no room for you on {title}, {starts_at}, at the "
        "moment. You are number {position} on the waiting list, and we will email "
        "you if a place comes free.\n"),
    "promoted": (
        "A place has come free: {title}",
        "Hello {name},\n\nGood news: you now have a place on {title}, "
        "{starts_at}.\n\n{dropout_instructions}\n"),
    "offer": (
        "A place is free, first to accept gets it: {title}",
        "Hello {name},\n\nA place has come free on {title}, {starts_at}. It goes "
        "to the first person on the waiting list to accept it, so log in and "
        "accept if you can come.\n"),
    "dropout": (
        "You have dropped out: {title}",
        "Hello {name},\n\nYou are no longer signed up for {title}, {starts_at}.\n"),
    "guest": (
        "Your guest booking has changed: {title}",
        "Hello {name},\n\nYour booking for {title}, {starts_at}, has changed.\n\n"
        "Guest: {guest_name}\nYour booking is now: {status}\n"),
    "time_changed": (
        "New time: {title}",
        "Hello {name},\n\n{title} will now start at {starts_at}. You keep your "
        "place or your spot on the waiting list.\n"),
    "cancelled": (
        "Cancelled: {title}",
        "Hello {name},\n\nSorry, {title}, {starts_at}, has been cancelled.\n"),
    "contact_notice": (
        "Late change: {title}",
        "Hello {name},\n\n{member_name}: {status}\n\nTrip: {title}, {starts_at}.\n\n"
        "You may want to phone people who don't see email.\n"),
}


class BrokenTemplate(ValueError):
    pass


def _check(kind, subject, body):
    allowed = PLACEHOLDERS + EXTRA_PLACEHOLDERS.get(kind, ())
    used = set()
    for text in (subject, body):
        try:
            parts = list(string.Formatter().parse(text))
        except ValueError as error:
            raise BrokenTemplate(f"unmatched curly bracket ({error})") from None
        for _, field, spec, conversion in parts:
            if field is None:
                continue
            if field not in allowed or spec or conversion:
                raise BrokenTemplate(f"unknown placeholder {{{field}}}")
            used.add(field)
    for field in REQUIRED.get(kind, ()):
        if field not in used:
            raise BrokenTemplate(f"{{{field}}} is missing")


def _read(path, kind):
    with open(path, encoding="utf-8-sig") as handle:
        first, _, body = handle.read().partition("\n")
    label, _, subject = first.partition(":")
    subject, body = subject.strip(), body.lstrip("\n")
    if label.strip().lower() != "subject" or not subject:
        raise BrokenTemplate("the first line must be 'Subject: ...'")
    if not body.strip():
        raise BrokenTemplate("there is no message after the subject")
    _check(kind, subject, body)
    return subject, body


class Templates:
    def __init__(self, directory):
        self._wording = {}
        for kind, built_in in BUILT_IN.items():
            path = os.path.join(directory, f"{kind}.txt")
            try:
                self._wording[kind] = _read(path, kind)
            except (OSError, ValueError) as error:
                log.error("template %s is unusable, sending the standard wording: %s",
                          path, error)
                self._wording[kind] = built_in

    def render(self, kind, values):
        """(subject, body) for this kind. `values` maps placeholder names to text."""
        subject, body = self._wording[kind]
        filled = dict.fromkeys(PLACEHOLDERS + EXTRA_PLACEHOLDERS.get(kind, ()), "")
        filled.update(DEFAULTS)
        filled.update({key: "" if value is None else value
                       for key, value in values.items()})
        # A newline from a trip title or name must not reach a mail header.
        return (" ".join(subject.format_map(filled).split()), body.format_map(filled))
