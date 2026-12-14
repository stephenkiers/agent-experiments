"""Email wording lives in templates/<kind>.txt so it can be edited without code.

The first line is "Subject: ...", then the body. {words} in braces are filled in.
Every template is checked at start-up; one broken later raises TemplateError,
and the mail that needs it is retried until it is mended.
"""
from __future__ import annotations

import re
from pathlib import Path

from .errors import TemplateError
from .models import MailKind

FOLDER = Path(__file__).resolve().parent.parent / "templates"
PLACEHOLDER = re.compile(r"\{(\w+)\}")

COMMON = {"name", "site"}
TRIP = COMMON | {"title", "when"}
PLACEHOLDERS: dict[MailKind, set[str]] = {
    MailKind.LOGIN: COMMON | {"link", "days"},
    MailKind.REMINDER: TRIP,
    MailKind.PROMOTED: TRIP | {"guest"},
    MailKind.PLACE_FREE: TRIP | {"free"},
    MailKind.PLACE_FREE_FOR_ONE: TRIP | {"free"},
    MailKind.ADDED_GOING: TRIP | {"guest"},
    MailKind.ADDED_WAITING: TRIP | {"guest"},
    MailKind.DROPPED_OUT: TRIP,
    MailKind.GUEST_REMOVED: TRIP,
    MailKind.GUEST_RENAMED: TRIP | {"guest"},
    MailKind.TRIP_CHANGED: TRIP | {"old_title", "old_when"},
    MailKind.CANCELLED: TRIP | {"reason"},
    MailKind.REOPENED: TRIP,
    MailKind.ORGANISER_ALERT: TRIP | {"free", "cause", "waiting_note"},
    MailKind.CONFIG_PROBLEM: COMMON | {"problem"},
}
# Placeholders an email is useless without.
ESSENTIAL = {MailKind.LOGIN: "link"}


def read(kind: MailKind) -> tuple[str, str]:
    """The unfilled subject and body. Raises TemplateError."""
    path = FOLDER / f"{kind.value}.txt"
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        raise TemplateError(f"cannot read {path}: {error}") from error
    first, _, body = text.partition("\n")
    subject = first[len("subject:"):].strip()
    if not first.lower().startswith("subject:") or not subject or not body.strip():
        raise TemplateError(f"{path} needs a 'Subject: ...' line followed by the message")
    unknown = set(PLACEHOLDER.findall(text)) - PLACEHOLDERS[kind]
    if unknown:
        raise TemplateError(f"{path} uses unknown placeholders: {', '.join(sorted(unknown))}")
    essential = ESSENTIAL.get(kind)
    if essential and f"{{{essential}}}" not in body:
        raise TemplateError(f"{path} must contain {{{essential}}}")
    return subject, body


def render(kind: MailKind, values: dict[str, str]) -> tuple[str, str]:
    """Raises TemplateError, also if a value the template uses was not supplied."""
    def fill(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in values:
            raise TemplateError(f"nothing to put in {{{key}}} for a {kind.value} email")
        return values[key]

    subject, body = read(kind)
    subject = " ".join(PLACEHOLDER.sub(fill, subject).split())
    body = PLACEHOLDER.sub(fill, body).strip() + "\n"
    return subject, re.sub(r"\n{3,}", "\n\n", body)


def check_all() -> None:
    """Raises TemplateError if any kind of mail cannot be written."""
    for kind in MailKind:
        read(kind)
