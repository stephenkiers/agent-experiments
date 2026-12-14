"""Email wording. templates/<kind>.txt is the club's to edit; original_templates/ is the fallback."""
import logging
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
CLUB_DIR = os.path.join(os.path.dirname(HERE), "templates")
ORIGINAL_DIR = os.path.join(HERE, "original_templates")

TRIP = {"name", "trip_title", "trip_time"}
PLACEHOLDERS = {
    "login": {"name", "link"},
    "welcome": {"name"},
    "signed_up": TRIP | {"guest_name"},
    "waiting": TRIP | {"guest_name", "position"},
    "dropped_out": TRIP,
    "promoted": TRIP | {"guest_name"},
    "offer": TRIP,
    "guest_changed": TRIP | {"guest_name"},
    "time_changed": TRIP | {"old_time"},
    "cancelled": TRIP,
    "late_dropout": TRIP | {"dropped_name", "waiting_list"},
    "reminder": TRIP | {"guest_name"},
}
REQUIRED = {"login": {"link"}}  # without these the email is useless
PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")


def _read(folder, kind):
    """Return (subject, body), or raise ValueError/OSError saying what is wrong."""
    with open(os.path.join(folder, f"{kind}.txt"), encoding="utf-8-sig") as f:
        lines = f.read().splitlines()
    if len(lines) < 3 or not lines[0].startswith("Subject:") or lines[1].strip():
        raise ValueError("it must be a 'Subject:' line, a blank line, then the message")
    subject, body = lines[0][len("Subject:"):].strip(), "\n".join(lines[2:]).strip() + "\n"
    if not subject or not body.strip():
        raise ValueError("the subject or message is empty")
    text = subject + "\n" + body
    used = set(PLACEHOLDER.findall(text))
    if used - PLACEHOLDERS[kind]:
        raise ValueError(f"unknown placeholders: {', '.join(sorted(used - PLACEHOLDERS[kind]))}")
    if REQUIRED.get(kind, set()) - used:
        raise ValueError(f"missing {{{'}, {'.join(REQUIRED[kind])}}}")
    if set("{}") & set(PLACEHOLDER.sub("", text)):
        raise ValueError("there is a stray { or }")
    return subject, body


def render(kind, values):
    try:
        subject, body = _read(CLUB_DIR, kind)
    except (OSError, ValueError) as e:
        logging.warning("Template templates/%s.txt is broken (%s); the original wording was sent.", kind, e)
        subject, body = _read(ORIGINAL_DIR, kind)

    def fill(text):
        return PLACEHOLDER.sub(lambda m: str(values[m.group(1)]), text)

    return fill(subject), fill(body)
