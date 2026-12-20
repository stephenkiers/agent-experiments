"""Email wording.

templates/<kind>.txt is what the secretary edits; club/default_templates/ holds
the original wording, used if an edited file is broken. A file is a line
"Subject: ...", a blank line, then the body. A line whose placeholders are all
empty (a guest's name when there's no guest, say) is left out.
"""
import os
import re

from . import errors

_HERE = os.path.dirname(os.path.abspath(__file__))
EDITABLE = os.path.join(os.path.dirname(_HERE), "templates")
ORIGINALS = os.path.join(_HERE, "default_templates")

_TRIP = {"member_name", "trip_title", "trip_time", "description", "guest_name"}
PLACEHOLDERS = {
    "login": {"member_name", "link"},
    "welcome": {"member_name"},
    "reminder": _TRIP,
    "signed_up": _TRIP,
    "waitlisted": _TRIP | {"position"},
    "dropped_out": _TRIP,
    "guest_changed": _TRIP | {"position"},
    "promoted": _TRIP,
    "offer": _TRIP | {"deadline"},
    "place_free": _TRIP | {"deadline"},
    "trip_changed": _TRIP,
    "trip_cancelled": _TRIP | {"reason"},
    "late_dropout": _TRIP,
    "reopened": _TRIP | {"position"},
}
_PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")


class BrokenTemplate(Exception):
    pass


def fill(source, kind, values):
    """Turn template text into (subject, body). Raises BrokenTemplate."""
    lines = source.replace("\r\n", "\n").split("\n")
    if len(lines) < 3 or not lines[0].startswith("Subject:") or lines[1].strip():
        raise BrokenTemplate("it needs a 'Subject:' line, then a blank line, then the message")
    allowed = PLACEHOLDERS[kind]

    def filled(line):
        names = _PLACEHOLDER.findall(line)
        leftover = _PLACEHOLDER.sub("", line)
        if "{" in leftover or "}" in leftover:
            raise BrokenTemplate("it has a stray { or }")
        unknown = [name for name in names if name not in allowed]
        if unknown:
            raise BrokenTemplate(f"{{{unknown[0]}}} can't be used in this email")
        if names and not any(str(values.get(name, "")) for name in names):
            return None
        return _PLACEHOLDER.sub(lambda match: str(values.get(match[1], "")), line)

    subject = filled(lines[0][len("Subject:"):].strip())
    body = [line for line in map(filled, lines[2:]) if line is not None]
    subject = " ".join((subject or "").split())
    if not subject or not "".join(body).strip():
        raise BrokenTemplate("the subject or the message is empty")
    return subject, "\n".join(body).strip() + "\n"


class Templates:
    def __init__(self, data_dir, folder=EDITABLE):
        self.data_dir = data_dir
        self.folder = folder

    def render(self, kind, values):
        name = f"{kind}.txt"
        try:
            with open(os.path.join(self.folder, name), encoding="utf-8-sig") as handle:
                return fill(handle.read(), kind, values)
        except (OSError, UnicodeDecodeError, BrokenTemplate) as problem:
            reason = problem if isinstance(problem, BrokenTemplate) else type(problem).__name__
            errors.record(self.data_dir,
                          f"templates/{name} can't be used ({reason}); sent the original wording.")
        with open(os.path.join(ORIGINALS, name), encoding="utf-8") as handle:
            return fill(handle.read(), kind, values)
