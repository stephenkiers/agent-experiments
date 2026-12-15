"""Outgoing mail: the wording templates, and the senders that take each message away.

A message is a dict with to, subject, body, kind and reply_to. The default sender writes it to
DATA_DIR/outbox as one JSON file. MAIL_SENDER may name a module whose send(message) does the job.
"""

import importlib
import os
import string
import time
import uuid

from .errors import StartupError
from .storage import atomic_write_json

# One template file per kind of mail, in the templates folder beside server.py.
KINDS = (
    "login", "reminder", "going", "waiting", "promoted", "offer", "open_place",
    "place_taken", "dropped", "removed", "trip_changed", "trip_cancelled", "organiser_alert",
)

# Every value a template may use. Anything not supplied for a message is left empty.
CONTEXT_KEYS = (
    "club_name", "site_url", "club_contact", "link", "trip_title", "starts_local",
    "claim_until", "position", "guest_line", "change_summary", "places_free",
)

_SUBJECT = "Subject: "


class Templates:
    """The subject and body for each kind of mail, read from the templates folder at start.

    A template file's first line is 'Subject: ...'. The rest, after one blank line, is the body.
    Values are inserted as $name.
    """

    def __init__(self, parts):
        self._parts = parts

    @classmethod
    def load(cls, folder):
        parts = {}
        for kind in KINDS:
            path = os.path.join(folder, f"{kind}.txt")
            try:
                with open(path, encoding="utf-8") as handle:
                    text = handle.read()
            except OSError as exc:
                raise StartupError(f"The mail template {kind}.txt cannot be read in {folder}.") from exc
            first, _, rest = text.partition("\n")
            if not first.startswith(_SUBJECT):
                raise StartupError(f"The first line of {kind}.txt must start with 'Subject: '.")
            parts[kind] = (first[len(_SUBJECT):], rest.lstrip("\n"))
        return cls(parts)

    def render(self, kind, values):
        subject, body = self._parts[kind]
        context = {key: "" for key in CONTEXT_KEYS}
        context.update({key: str(value) for key, value in values.items()})
        return (string.Template(subject).safe_substitute(context),
                string.Template(body).safe_substitute(context))


class OutboxSender:
    """The default sender: one JSON file per message in DATA_DIR/outbox."""

    def __init__(self, folder):
        self._folder = folder
        os.makedirs(folder, exist_ok=True)

    def __call__(self, message):
        name = f"{time.time_ns():020d}-{uuid.uuid4().hex[:8]}-{message['kind']}.json"
        atomic_write_json(os.path.join(self._folder, name), message)


def load_sender(module_name, outbox_folder):
    """The sender for this run: MAIL_SENDER's send() if set, otherwise the outbox."""
    if not module_name:
        return OutboxSender(outbox_folder)
    try:
        module = importlib.import_module(module_name)
    except Exception as exc:
        raise StartupError(f"MAIL_SENDER module {module_name!r} cannot be imported ({exc}).") from exc
    send = getattr(module, "send", None)
    if not callable(send):
        raise StartupError(f"MAIL_SENDER module {module_name!r} has no send(message) function.")
    return send
