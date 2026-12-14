"""Ways of sending mail, chosen with the MAIL_SENDER environment variable.

To add a mail service, write a class that takes data_dir and follows the Sender protocol,
and set MAIL_SENDER to "package.module:ClassName".
"""
import importlib
import json
import os
from typing import Protocol

from .errors import StartupError
from .models import Message
from .settings import DEFAULT_SENDER


class Sender(Protocol):
    instant: bool  # True if quick enough to send before replying to a request

    def send(self, mail_id: int, message: Message) -> None:
        """Send, or raise SendError or OSError so that it is retried.

        Wrap any other exception your mail library raises in SendError, and give network
        calls a timeout. The same mail_id may be sent twice after a crash.
        """


class OutboxSender:
    """Writes each message as a JSON file in DATA_DIR/outbox/."""

    instant = True

    def __init__(self, data_dir: str) -> None:
        self.folder = os.path.join(data_dir, "outbox")

    def send(self, mail_id: int, message: Message) -> None:
        os.makedirs(self.folder, exist_ok=True)
        # Named after the mail, so sending again after a crash overwrites, not duplicates.
        path = os.path.join(self.folder, f"{mail_id:08d}.json")
        with open(path + ".tmp", "w", encoding="utf-8") as handle:
            json.dump(message.as_json(), handle, ensure_ascii=False, indent=2)
        os.replace(path + ".tmp", path)


def load_sender(name: str, data_dir: str) -> Sender:
    """Raises StartupError if MAIL_SENDER cannot be loaded, so mistakes show at once."""
    if name == DEFAULT_SENDER:
        return OutboxSender(data_dir)
    module_name, _, class_name = name.partition(":")
    try:
        factory = getattr(importlib.import_module(module_name), class_name)
        sender: Sender = factory(data_dir)
    except (ImportError, AttributeError, TypeError, ValueError, OSError) as error:
        raise StartupError(f"MAIL_SENDER {name!r} could not be loaded: {error}") from None
    if not callable(getattr(sender, "send", None)):
        raise StartupError(f"MAIL_SENDER {name!r} has no send method")
    return sender
