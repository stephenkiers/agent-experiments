"""Outgoing mail: the wording templates, and the sender that carries each message away.

A message is a dict with `to` (one address), `subject`, `body`, `kind` and `reply_to`
(a list of addresses). The default sender writes it as one JSON file in `DATA_DIR/outbox/`.
Setting `MAIL_SENDER` to an importable module replaces that: its `send(message)` gets
every message instead.
"""

import importlib
import json
import os
import string
import uuid
from datetime import datetime

from .errors import StartupError

KINDS = (
    "login",
    "reminder",
    "going",
    "waiting",
    "offer",
    "open_place",
    "place_gone",
    "dropped",
    "trip_cancelled",
    "trip_changed",
    "empty_place",
)


class Templates:
    """One text file per kind of mail. The first line is `Subject: ...`, then a blank line, then the body.

    A `$name` in a template is replaced by its value. Words that are not known are left as written.
    """

    def __init__(self, texts):
        self._texts = texts

    @classmethod
    def load(cls, folder):
        texts = {}
        for kind in KINDS:
            path = os.path.join(folder, f"{kind}.txt")
            if not os.path.exists(path):
                raise StartupError(f"The mail template {path} is missing, so the server will not start.")
            with open(path, encoding="utf-8") as handle:
                texts[kind] = handle.read()
        return cls(texts)

    def render(self, kind, values):
        text = self._texts[kind]
        first, _, rest = text.partition("\n")
        subject = first.removeprefix("Subject:").strip()
        body = rest.lstrip("\n")
        template = string.Template
        return template(subject).safe_substitute(values), template(body).safe_substitute(values)


def outbox_sender(data_dir):
    """Return a send(message) that writes the message as one file in DATA_DIR/outbox."""
    outbox = os.path.join(data_dir, "outbox")
    staging = os.path.join(data_dir, "staging")

    def send(message):
        os.makedirs(outbox, exist_ok=True)
        os.makedirs(staging, exist_ok=True)
        name = f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}-{uuid.uuid4().hex}.json"
        staged = os.path.join(staging, name)
        with open(staged, "w", encoding="utf-8") as handle:
            json.dump(message, handle, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        # Written in staging and then moved, so the outbox never shows a half-written file.
        os.replace(staged, os.path.join(outbox, name))

    return send


def load_sender(module_name):
    """Return the send function of the module named by MAIL_SENDER. Raises StartupError if unusable."""
    try:
        module = importlib.import_module(module_name)
    except ImportError as error:
        raise StartupError(
            f"MAIL_SENDER names {module_name!r}, which cannot be imported: {error}."
        ) from error
    send = getattr(module, "send", None)
    if not callable(send):
        raise StartupError(f"The module {module_name!r} named by MAIL_SENDER has no send function.")
    return send
