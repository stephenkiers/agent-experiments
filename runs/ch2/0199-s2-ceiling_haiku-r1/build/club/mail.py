"""Outgoing mail: the wording templates, and the sender.

Each mail is a plain-text message with `to` (one address), `subject`, `body`,
`kind` and `reply_to` (a list of addresses). By default it is written as one
JSON file in DATA_DIR/outbox/. If MAIL_SENDER names a module, that module's
`send(message)` gets each message instead and the outbox stays empty.
"""

import importlib
import json
import os

from .config import ConfigError

# One template file per kind, in the templates/ folder beside server.py.
KINDS = (
    "login",
    "reminder",
    "booked",
    "waiting",
    "moved_up",
    "offer",
    "offer_gone",
    "dropped_out",
    "trip_changed",
    "cancelled",
    "empty_place",
)


class _Values(dict):
    """Template values. A value a template uses but was not given is left empty."""

    def __missing__(self, key):
        return ""


class Templates:
    """The wording for every kind of mail, read once at start-up.

    A template file starts with a line 'Subject: ...', a blank line, then the body.
    """

    def __init__(self, folder):
        self._parts = {}
        for kind in KINDS:
            path = os.path.join(folder, kind + ".txt")
            try:
                with open(path, encoding="utf-8") as handle:
                    text = handle.read()
            except OSError as error:
                raise ConfigError(f"The mail template {path} could not be read: {error.strerror}.")
            subject_line, _, body = text.partition("\n")
            if not subject_line.startswith("Subject: "):
                raise ConfigError(f"The mail template {path} must start with a line 'Subject: ...'.")
            self._parts[kind] = (subject_line[len("Subject: "):].strip(), body.lstrip("\n"))

    def render(self, kind, values):
        """Return (subject, body) for a kind of mail, filled in from `values`."""
        subject, body = self._parts[kind]
        filled = _Values(values)
        return subject.format_map(filled), body.format_map(filled)


def load_sender(module_name):
    """Import the module named by MAIL_SENDER and check it has a send(message) function."""
    try:
        module = importlib.import_module(module_name)
    except Exception as error:  # any import problem is a start-up problem
        raise ConfigError(f"MAIL_SENDER names a module that cannot be loaded ({module_name}: {error}).")
    if not callable(getattr(module, "send", None)):
        raise ConfigError(f"The MAIL_SENDER module {module_name} has no send(message) function.")
    return module


class Mailer:
    """Writes or hands on outgoing mail."""

    def __init__(self, data_dir, templates, sender=None):
        self._templates = templates
        self._sender = sender
        self._outbox = os.path.join(data_dir, "outbox")
        self._tmp = os.path.join(data_dir, "outgoing.tmp")
        if sender is None:
            os.makedirs(self._outbox, exist_ok=True)

    def render(self, kind, values):
        return self._templates.render(kind, values)

    def send(self, message):
        """Deliver one message. Raises if delivery fails; the caller keeps the message."""
        if self._sender is not None:
            self._sender.send(dict(message))
            return
        path = os.path.join(self._outbox, f"{message['id']:08d}.json")
        with open(self._tmp, "w", encoding="utf-8") as handle:
            json.dump(message, handle, indent=1, sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(self._tmp, path)
