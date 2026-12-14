"""Ways of sending mail, chosen with the MAIL_SENDER environment variable.

A sender is a class taking the data folder, with one method:

    send(message, message_id)

`message` has to, subject, body, kind and sometimes reply_to (a list). Raise any
exception if it could not be sent; it will be retried. `message_id` stays the
same across retries. To add a mail service, write such a class and either add it
to SENDERS or set MAIL_SENDER=some.module:ClassName.
"""
import importlib
import json
import os

from .errors import StartupError


class OutboxSender:
    """Writes each email as a JSON file in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.outbox = os.path.join(data_dir, "outbox")

    def send(self, message, message_id):
        os.makedirs(self.outbox, exist_ok=True)
        # Written elsewhere then renamed, so a reader never sees half a file.
        partial = os.path.join(self.data_dir, f".{message_id}.partial")
        with open(partial, "w", encoding="utf-8") as handle:
            json.dump(message, handle, ensure_ascii=False, indent=2)
        os.replace(partial, os.path.join(self.outbox, f"{message_id}.json"))


SENDERS = {"outbox": OutboxSender}


def create(name, data_dir):
    name = name or "outbox"
    if name in SENDERS:
        return SENDERS[name](data_dir)
    module, _, attribute = name.partition(":")
    try:
        return getattr(importlib.import_module(module), attribute)(data_dir)
    except (ImportError, AttributeError, ValueError) as problem:
        raise StartupError(f"MAIL_SENDER={name!r} is not a known mail sender ({problem}). "
                           f"Use one of: {', '.join(SENDERS)}, or module:ClassName") from None
