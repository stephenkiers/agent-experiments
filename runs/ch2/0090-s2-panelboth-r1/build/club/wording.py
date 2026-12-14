"""Email wording. The secretary edits templates/<kind>.txt; STANDARD is the fallback."""
import logging
import os
import re

SIGN_OFF = "\n\nYour walking club\n"

STANDARD = {
    "login": ("Your login link",
              "Hello {name},\n\nUse this link to log in:\n\n{link}\n\n"
              "If you did not ask for it, you can ignore this email."),
    "reminder": ("Reminder: {title}, {starts_at}",
                 "Hello {name},\n\nYou have a place on {title}, which starts {starts_at}.\n\n"
                 "{dropout_instructions}"),
    "signup": ("You have a place: {title}",
               "Hello {name},\n\nYou have a place on {title}, {starts_at}.\n\n{dropout_instructions}"),
    "waiting": ("You are on the waiting list: {title}",
                "Hello {name},\n\nYou are number {position} on the waiting list for {title}, "
                "{starts_at}. We will email you if a place comes up.\n\n{dropout_instructions}"),
    "promoted": ("A place has come up: {title} is yours",
                 "Hello {name},\n\nGood news: you have moved off the waiting list and now have a "
                 "place on {title}, {starts_at}.\n\n{dropout_instructions}"),
    "offer": ("A place is free: {title}",
              "Hello {name},\n\nA place has come free on {title}, {starts_at}. It is not given out "
              "automatically this close to the trip. The first person on the waiting list to accept "
              "it gets it, so open the trip and accept if you can come."),
    "dropout": ("You have dropped out: {title}",
                "Hello {name},\n\nYou are no longer booked on {title}, {starts_at}. If this is a "
                "mistake, reply to this email."),
    "guest": ("Your guest: {title}",
              "Hello {name},\n\nYour booking for {title}, {starts_at}, has changed: {status}."),
    "time_changed": ("New time: {title}",
                     "Hello {name},\n\n{title} now starts {starts_at}. You are still {status}.\n\n"
                     "{dropout_instructions}"),
    "cancelled": ("Cancelled: {title}",
                  "Hello {name},\n\nWe are sorry: {title}, {starts_at}, has been cancelled."),
    "contact_notice": ("Late change: {title}",
                       "Hello {name},\n\n{member_name} {status} on {title}, {starts_at}. You may "
                       "want to phone anyone who does not read email in time."),
}

PLACEHOLDERS = {"name", "title", "starts_at", "status", "position", "guest_name", "link",
                "dropout_instructions", "member_name"}
_FIELD = re.compile(r"\{(\w+)\}")


def as_file(kind):
    subject, body = STANDARD[kind]
    return "Subject: %s\n%s%s" % (subject, body, SIGN_OFF)


def _parse(kind, text):
    """(subject, body) from a template file, or ValueError saying what is wrong."""
    first, _, body = text.partition("\n")
    if not first.startswith("Subject:") or not first[8:].strip():
        raise ValueError("the first line must be 'Subject: ...'")
    body = body.strip("\n")
    if not body.strip():
        raise ValueError("there is no message under the subject")
    used = set(_FIELD.findall(text))
    if used - PLACEHOLDERS:
        raise ValueError("unknown placeholder {%s}" % sorted(used - PLACEHOLDERS)[0])
    if "{" in _FIELD.sub("", text) or "}" in _FIELD.sub("", text):
        raise ValueError("there is a stray { or }")
    if kind == "login" and "{link}" not in body:
        raise ValueError("the login email must contain {link}")
    return first[8:].strip(), body + "\n"


class Templates:
    def __init__(self, folder):
        self.wording = {}
        for kind in STANDARD:
            path = os.path.join(folder, kind + ".txt")
            try:
                with open(path, encoding="utf-8-sig") as handle:
                    self.wording[kind] = _parse(kind, handle.read())
            except (OSError, ValueError) as error:
                logging.warning("Using the standard wording for %r: %s: %s", kind, path, error)
                self.wording[kind] = _parse(kind, as_file(kind))

    def render(self, kind, values):
        def fill(text):
            return _FIELD.sub(lambda m: str(values.get(m.group(1), "")), text)

        subject, body = self.wording[kind]
        return fill(subject), fill(body)
