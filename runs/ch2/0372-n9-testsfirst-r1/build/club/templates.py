"""Email wording.

The secretary edits templates/<kind>.txt. templates/originals/ holds the wording
we fall back on if an edited file is broken.
"""
import os
import re

from . import errors

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")

_TRIP = {"member_name", "trip_title", "trip_time"}
KINDS = {   # kind: the placeholders it may use
    "login": {"member_name", "link"},
    "welcome": {"member_name"},
    "signed_up": _TRIP | {"description", "guest_name"},
    "waitlisted": _TRIP | {"description", "guest_name", "position"},
    "dropped_out": _TRIP,
    "guest_changed": _TRIP | {"guest_name"},
    "promoted": _TRIP | {"description", "guest_name"},
    "offer": _TRIP | {"guest_name", "deadline"},
    "place_free": _TRIP | {"guest_name"},
    "trip_changed": _TRIP | {"description"},
    "trip_cancelled": _TRIP | {"reason"},
    "reopened": _TRIP | {"description"},
    "reminder": _TRIP | {"description", "guest_name"},
    "late_dropout": _TRIP,
}
PLACEHOLDER = re.compile(r"\{(\w*)\}")


def _fill(kind, path, values):
    with open(path, encoding="utf-8-sig") as f:
        lines = f.read().splitlines()
    if len(lines) < 3 or not lines[0].startswith("Subject: ") or lines[1].strip():
        raise ValueError("it needs a 'Subject: ...' line, a blank line, then the message")
    text = "\n".join(lines)
    unknown = set(PLACEHOLDER.findall(text)) - KINDS[kind]
    if unknown or set("{}") & set(PLACEHOLDER.sub("", text)):
        raise ValueError(f"it has a placeholder this email cannot use: {sorted(unknown)}")
    if kind == "login" and "{link}" not in text:
        raise ValueError("the {link} is missing")

    def substitute(line):
        return PLACEHOLDER.sub(lambda m: str(values.get(m.group(1), "")), line)

    # A line whose placeholder has nothing to show (no guest, no reason) is left out.
    body = [substitute(line) for line in lines[2:]
            if all(str(values.get(name, "")) for name in PLACEHOLDER.findall(line))]
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(body)).strip()
    if not body:
        raise ValueError("the message is empty")
    return substitute(lines[0][len("Subject: "):]).strip(), body + "\n"


def render(kind, values, data_dir, folder=FOLDER):
    """(subject, body) for one email."""
    try:
        return _fill(kind, os.path.join(folder, kind + ".txt"), values)
    except (OSError, ValueError) as e:
        errors.record(data_dir, f"templates/{kind}.txt is broken, so the original wording "
                                f"was sent instead: {e}")
        return _fill(kind, os.path.join(FOLDER, "originals", kind + ".txt"), values)
