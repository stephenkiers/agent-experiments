"""Email wording: one text file per kind of mail, read each time so edits apply at once.

The first line is `Subject: ...`; the rest is the body. `$word` is replaced with a value. If a file
in templates/ is missing or broken, the copy in club/original_wording/ is used instead.
"""
import logging
import os
from string import Template

HERE = os.path.dirname(os.path.abspath(__file__))
ORIGINALS = os.path.join(HERE, "original_wording")
EDITABLE = os.path.join(os.path.dirname(HERE), "templates")

# Placeholders without which the email would be useless.
REQUIRED = {"login": "link", "offer": "deadline", "waiting": "position"}
# Variants of a kind that have their own wording.
KIND_OF = {"promoted_without_guest": "promoted", "free_place_without_guest": "free_place"}


class Templates:
    def __init__(self, folder=None):
        self.folder = folder or EDITABLE

    def render(self, name, values):
        """Return (kind, subject, body)."""
        try:
            subject, body = self._render(self.folder, name, values)
        except (OSError, ValueError, KeyError) as error:
            logging.error("template %s.txt is broken (%r); using the original", name, error)
            subject, body = self._render(ORIGINALS, name, values)
        return KIND_OF.get(name, name), subject, body

    @staticmethod
    def _render(folder, name, values):
        with open(os.path.join(folder, name + ".txt"), encoding="utf-8-sig") as f:
            first, _, rest = f.read().partition("\n")
        if not first.startswith("Subject:") or not rest.strip():
            raise ValueError("needs a 'Subject:' first line and a body")
        needed = REQUIRED.get(name)
        if needed and f"${needed}" not in rest and f"${{{needed}}}" not in rest:
            raise ValueError(f"the body must contain ${needed}")
        subject_values = {k: v for k, v in values.items() if k != "link"}  # never in a subject
        return (Template(first[len("Subject:"):].strip()).substitute(subject_values),
                Template(rest.strip() + "\n").substitute(values))
