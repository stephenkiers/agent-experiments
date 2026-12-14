"""Turning templates/<kind>.txt into a subject and body."""
import os
import re
import string
from typing import Mapping, Tuple

from .errors import TemplateError
from .models import MailKind

FOLDER = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates")
SUBJECT_PREFIX = "Subject:"


def render(kind: MailKind, words: Mapping[str, str]) -> Tuple[str, str]:
    """Return (subject, body). Raises TemplateError, including for an unknown $word."""
    name = f"templates/{kind.value}.txt"
    try:
        with open(os.path.join(FOLDER, f"{kind.value}.txt"), encoding="utf-8-sig") as handle:
            first, _, rest = handle.read().partition("\n")
        if not first.startswith(SUBJECT_PREFIX):
            raise TemplateError(f"{name} must start with '{SUBJECT_PREFIX}'")
        subject = string.Template(first[len(SUBJECT_PREFIX):].strip()).substitute(words)
        body = string.Template(rest.strip()).substitute(words)
    except KeyError as error:
        raise TemplateError(f"{name} uses ${error.args[0]}, which this email does not have; "
                            "write $$ for a dollar sign") from None
    except (OSError, ValueError) as error:  # ValueError: a stray $ or bad encoding
        raise TemplateError(f"{name}: {error}") from None
    if kind is MailKind.LOGIN and words["link"] not in body:
        raise TemplateError(f"{name} has lost its $link")
    # A placeholder that is empty this time must not leave a gap behind.
    return " ".join(subject.split()), re.sub(r"\n{3,}", "\n\n", body).strip() + "\n"
