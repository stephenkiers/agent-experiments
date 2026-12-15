"""Email wording: templates/<kind>.txt, with the built-in wording as the fallback."""

import logging
import os

from .default_templates import DEFAULTS

log = logging.getLogger("walkclub.templates")


class MailText:
    def __init__(self, folder):
        self._folder = folder

    def render(self, kind, values):
        """Return (subject, body) for a kind of email, filled in from `values`.

        A missing or broken template file is logged, and the built-in wording is used.
        """
        try:
            with open(os.path.join(self._folder, f"{kind}.txt"), encoding="utf-8") as handle:
                return _fill(handle.read(), values)
        except Exception as error:  # a bad edit must never stop mail going out
            log.warning(
                "Template %s.txt could not be used (%s); sending the built-in wording instead.",
                kind, error,
            )
            return _fill(DEFAULTS[kind], values)


def _fill(text, values):
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines[0].startswith("Subject:"):
        raise ValueError("the first line must start with 'Subject:'")
    if len(lines) < 2 or lines[1].strip():
        raise ValueError("the second line must be blank")
    subject = lines[0][len("Subject:"):].strip().format(**values)
    body = "\n".join(lines[2:]).strip().format(**values) + "\n"
    if not subject:
        raise ValueError("the subject is empty")
    return subject, body
