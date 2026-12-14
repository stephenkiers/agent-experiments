"""Email wording, read from templates/<kind>.txt each time so edits apply at once."""
import logging
import re
from pathlib import Path
from string import Template

log = logging.getLogger("club")

# Values a mail is useless without: added at the end if an edit loses them.
ESSENTIAL = {"login": ["link"]}


class Templates:
    def __init__(self, folder):
        self.folder = Path(folder)

    def render(self, kind, values):
        """Return (subject, body). A damaged template never blocks the action."""
        try:
            text = (self.folder / f"{kind}.txt").read_text(encoding="utf-8-sig", errors="replace")
        except OSError as error:
            log.error("template for %r unreadable: %s", kind, error)
            text = f"Subject: Message from the walking club ({kind})\n\n" + "\n".join(
                f"{key}: {value}" for key, value in values.items() if value)
        first, _, body = text.partition("\n")
        if first.lower().startswith("subject:"):
            subject = first[len("subject:"):]
        else:
            subject, body = "Message from the walking club", text
        subject = " ".join(Template(subject).safe_substitute(values).split())
        for key in ESSENTIAL.get(kind, []):
            if f"${key}" not in body and f"${{{key}}}" not in body:
                body += f"\n${key}\n"
        body = Template(body.strip("\n")).safe_substitute(values)
        body = re.sub(r"\n{3,}", "\n\n", body).strip() + "\n"  # gaps left by empty values
        return subject, body
