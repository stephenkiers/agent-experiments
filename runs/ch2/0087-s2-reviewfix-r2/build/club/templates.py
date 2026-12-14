"""Email wording, one text file per kind of mail in the templates/ folder.

The first line is "Subject: ...", then a blank line, then the body. Words
starting with $ are filled in ($$ gives a plain dollar sign). Files are read
each time, so an edit takes effect at once. A mail whose file has a mistake is
held, listed for organisers as a failure, and sent once the file is fixed.
"""
from __future__ import annotations

import pathlib
import string

from .errors import TemplateError
from .models import MailKind

FOLDER = pathlib.Path(__file__).resolve().parent.parent / "templates"

# Every word a file may use. Those that do not apply to a mail are left empty.
PLACEHOLDERS = (
    "name", "site_url", "title", "when", "details", "guest_line", "reason_line", "place",
    "party", "free", "waiting_names", "changes", "link", "days", "problem",
)

# Values an email is useless without. They are added if the wording drops them.
ESSENTIAL = {MailKind.LOGIN: ("link",)}


def render(kind: MailKind, values: dict[str, str]) -> tuple[str, str]:
    """Subject and body. Raises TemplateError."""
    name = f"templates/{kind.value}.txt"
    try:
        text = (FOLDER / f"{kind.value}.txt").read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        raise TemplateError(f"{name} cannot be read") from error
    first, _, rest = text.partition("\n")
    if not first.lower().startswith("subject:"):
        raise TemplateError(f"{name} must start with a 'Subject:' line")
    complete = {**dict.fromkeys(PLACEHOLDERS, ""), **values}

    def fill(part: str) -> str:
        try:
            return string.Template(part).substitute(complete)
        except KeyError as error:
            raise TemplateError(f"{name} uses an unknown word ${error.args[0]}") from error
        except ValueError as error:
            raise TemplateError(f"{name} has a stray $ (write $$ for a dollar)") from error

    subject = " ".join(fill(first[len("subject:"):]).split())
    body = fill(rest.lstrip("\n")).rstrip() + "\n"
    while "\n\n\n" in body:  # empty values leave gaps; close them up
        body = body.replace("\n\n\n", "\n\n")
    for key in ESSENTIAL.get(kind, ()):
        if complete[key] not in body:
            body += f"\n{complete[key]}\n"
    return subject, body
