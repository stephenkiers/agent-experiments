"""Email wording. templates/<kind>.txt is what the secretary edits; ORIGINALS is the
fallback if an edit breaks a file."""
import logging
import re
from pathlib import Path

from .originals import ORIGINALS

log = logging.getLogger("club")

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"
PLACEHOLDER = re.compile(r"\{(\w+)\}")

TRIP = ("name", "trip_title", "trip_time")
ALLOWED = {
    "login": ("name", "link"),
    "welcome": ("name",),
    "reminder": TRIP + ("guest_name",),
    "signed_up": TRIP + ("guest_name",),
    "waiting": TRIP + ("guest_name", "position"),
    "dropped_out": TRIP,
    "promoted": TRIP + ("guest_name",),
    "offer": TRIP + ("guest_name",),
    "guest_changed": TRIP + ("guest_name",),
    "time_changed": TRIP + ("old_time",),
    "cancelled": TRIP,
    "reopened": TRIP,
    "late_dropout": TRIP + ("dropped_name", "waiting_list"),
}
REQUIRED = {"login": ("link",)}


def parse_template(kind, text):
    """Return (subject, body), or raise ValueError saying what is wrong."""
    lines = text.replace("\r\n", "\n").lstrip("\ufeff").split("\n")
    if len(lines) < 3 or not lines[0].startswith("Subject:") or lines[1].strip():
        raise ValueError("it must start with a 'Subject:' line and then a blank line")
    subject, body = lines[0][len("Subject:"):].strip(), "\n".join(lines[2:])
    if not subject or not body.strip():
        raise ValueError("the subject or the body is empty")
    both = subject + "\n" + body
    unknown = set(PLACEHOLDER.findall(both)) - set(ALLOWED[kind])
    if unknown:
        raise ValueError(f"unknown placeholders: {', '.join(sorted(unknown))}")
    if "{" in PLACEHOLDER.sub("", both) or "}" in PLACEHOLDER.sub("", both):
        raise ValueError("there is a stray { or }")
    for name in REQUIRED.get(kind, ()):
        if "{%s}" % name not in body:
            raise ValueError(f"the body must contain {{{name}}}")
    return subject, body


def render(kind, values, directory=TEMPLATE_DIR):
    path = Path(directory) / f"{kind}.txt"
    try:
        subject, body = parse_template(kind, path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        log.warning("Template %s is broken (%s); sent the original wording.", path, error)
        subject, body = parse_template(kind, ORIGINALS[kind])

    def fill(text):
        return PLACEHOLDER.sub(lambda match: str(values[match[1]]), text)

    return " ".join(fill(subject).split()), fill(body)
