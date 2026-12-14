"""Email wording. Each kind of mail is one text file the secretary can edit.

A file is a ``Subject:`` line, a blank line, then the body. Fill-in fields look
like ``{name}``. ``templates/`` holds the club's wording; if a file there is
missing or has a mistake, the copy in ``club/default_templates/`` is used.
"""
import logging
import re
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
BUILT_IN = PACKAGE / "default_templates"
EDITABLE = PACKAGE.parent / "templates"

FIELD = re.compile(r"\{([a-z_]+)\}")
log = logging.getLogger(__name__)


def _fill(source, fields):
    if "{" in FIELD.sub("", source) or "}" in FIELD.sub("", source):
        raise ValueError("a { or } that is not part of a fill-in field")
    unknown = sorted(set(FIELD.findall(source)) - set(fields))
    if unknown:
        raise ValueError(f"unknown fill-in field(s): {', '.join(unknown)}")
    return FIELD.sub(lambda match: str(fields[match.group(1)]), source)


def _render_file(path, fields):
    subject, _, body = path.read_text(encoding="utf-8-sig").partition("\n")
    if not subject.startswith("Subject:"):
        raise ValueError("the first line must start with 'Subject:'")
    return (_fill(subject[len("Subject:"):].strip(), fields),
            _fill(body.lstrip("\r\n"), fields))


class Templates:
    def __init__(self, folder=EDITABLE):
        self.folder = Path(folder)

    def render(self, kind, fields):
        """Return (subject, body) for one kind of mail."""
        try:
            return _render_file(self.folder / f"{kind}.txt", fields)
        except (OSError, ValueError) as error:
            log.warning("templates/%s.txt not used, sending the built-in wording: %s",
                        kind, error)
            return _render_file(BUILT_IN / f"{kind}.txt", fields)
