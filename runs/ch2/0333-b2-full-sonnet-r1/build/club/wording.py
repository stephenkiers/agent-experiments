"""Email wording: templates/<kind>.txt, with the standard wording as a fallback."""
import logging
import os
import string

PLACEHOLDERS = {"name", "title", "starts_at", "status", "position", "guest_name",
                "link", "dropout_instructions", "member_name"}

# Used only if a file in templates/ is missing or broken.
STANDARD = {
    "login": ("Your link to log in",
              "Hello {name},\n\nUse this link to log in:\n{link}\n"),
    "signup": ("You have a place: {title}",
               "Hello {name},\n\nYou have a place on {title}, {starts_at}.\n\n{dropout_instructions}\n"),
    "waiting": ("Waiting list: {title}",
                "Hello {name},\n\nYou are number {position} on the waiting list for {title}, "
                "{starts_at}.\n\n{dropout_instructions}\n"),
    "promoted": ("You now have a place: {title}",
                 "Hello {name},\n\nYou now have a place on {title}, {starts_at}.\n\n"
                 "{dropout_instructions}\n"),
    "offer": ("A place is free: {title}",
              "Hello {name},\n\nA place has come free on {title}, {starts_at}. The first person "
              "to accept gets it. Log in to the sign-up page to accept.\n"),
    "dropout": ("You have dropped out: {title}",
                "Hello {name},\n\nYou are no longer down for {title}, {starts_at}.\n"),
    "guest": ("Your guest: {title}",
              "Hello {name},\n\nYour guest booking for {title}, {starts_at}, has changed. "
              "{status}\n"),
    "time_changed": ("New time: {title}",
                     "Hello {name},\n\n{title} now starts {starts_at}. {status}\n\n"
                     "{dropout_instructions}\n"),
    "cancelled": ("Cancelled: {title}",
                  "Hello {name},\n\n{title}, {starts_at}, has been cancelled.\n"),
    "reminder": ("Reminder: {title}",
                 "Hello {name},\n\nA reminder that you have a place on {title}, {starts_at}. "
                 "{status}\n\n{dropout_instructions}\n"),
    "contact_notice": ("Late change: {title}",
                       "Hello {name},\n\nA late change to {title}, {starts_at}: {member_name} "
                       "{status}.\nYou may want to phone people who do not read email.\n"),
}


def _check(kind, subject, body):
    used = set()
    for part in (subject, body):
        for _, field, spec, conversion in string.Formatter().parse(part):
            if field is None:
                continue
            if field not in PLACEHOLDERS or spec or conversion:
                raise ValueError(f"unknown placeholder {{{field}}}")
            used.add(field)
    if not subject.strip() or not body.strip():
        raise ValueError("the subject or the body is empty")
    if kind == "login" and "link" not in used:
        raise ValueError("the login email must contain {link}")


def load(folder):
    templates = {}
    for kind, standard in STANDARD.items():
        try:
            with open(os.path.join(folder, f"{kind}.txt"), encoding="utf-8-sig") as f:
                first, _, body = f.read().partition("\n")
            if not first.startswith("Subject:"):
                raise ValueError("the first line must start with 'Subject:'")
            subject = first[len("Subject:"):].strip()
            body = body.lstrip("\n")
            _check(kind, subject, body)
            templates[kind] = (subject, body)
        except (OSError, ValueError) as e:
            logging.warning("templates/%s.txt: %s. Sending the standard wording instead.", kind, e)
            templates[kind] = standard
    return templates


def render(templates, kind, **values):
    values = {name: values.get(name, "") for name in PLACEHOLDERS}
    subject, body = templates[kind]
    return subject.format_map(values), body.format_map(values)
