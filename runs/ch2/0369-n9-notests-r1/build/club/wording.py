"""Turns a template file into the subject and body of an email.

The secretary edits templates/*.txt. If an edited file is broken, the copy in
club/original_templates/ is used instead and the problem is logged.
"""
import logging
import os
import string

HERE = os.path.dirname(os.path.abspath(__file__))
EDITABLE = os.path.join(HERE, os.pardir, "templates")
ORIGINALS = os.path.join(HERE, "original_templates")

_TRIP = {"member_name", "trip_title", "trip_time", "description", "guest_name"}
PLACEHOLDERS = {
    "login": {"member_name", "link"},
    "welcome": {"member_name"},
    "signed_up": _TRIP,
    "waitlisted": _TRIP | {"position"},
    "dropped_out": _TRIP,
    "guest_changed": _TRIP,
    "promoted": _TRIP,
    "offer": _TRIP | {"deadline"},
    "place_free": _TRIP,
    "trip_changed": _TRIP,
    "trip_cancelled": _TRIP | {"reason"},
    "late_dropout": _TRIP,
    "reminder": _TRIP,
    "reopened": _TRIP,
}


def _fill(folder, kind, values):
    with open(os.path.join(folder, kind + ".txt"), encoding="utf-8-sig") as handle:
        lines = handle.read().splitlines()
    if len(lines) < 3 or not lines[0].startswith("Subject:") or lines[1].strip():
        raise ValueError("it needs a 'Subject:' line, a blank line, then the message")
    subject = lines[0][len("Subject:"):].strip()
    body = "\n".join(lines[2:]).strip()
    if not subject or not body:
        raise ValueError("the subject or the message is empty")
    used = set()
    for text in (subject, body):
        for _, name, spec, conversion in string.Formatter().parse(text):
            if name is None:
                continue
            if name not in PLACEHOLDERS[kind] or spec or conversion:
                raise ValueError("{%s} can't be used in this email" % name)
            used.add(name)
    if kind == "login" and "link" not in used:
        raise ValueError("the login email must include {link}")
    subject = " ".join(subject.format_map(values).split())
    return subject, body.format_map(values) + "\n"


def render(kind, values):
    values = {name: values.get(name, "") for name in PLACEHOLDERS[kind]}
    try:
        return _fill(EDITABLE, kind, values)
    except (OSError, ValueError) as error:
        logging.error("templates/%s.txt is broken, sent the original wording: %s", kind, error)
        return _fill(ORIGINALS, kind, values)
