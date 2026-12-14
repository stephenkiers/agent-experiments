"""How a finished email leaves the service.

To move to a real mail service, write a function with the same shape as
send_to_outbox and set MAIL_SENDER to "your_module:your_function". It must
raise if the message was not accepted, and should time out rather than hang.
"""
from __future__ import annotations

import importlib
import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .errors import SettingsError

Sender = Callable[[dict[str, Any], Path, str], None]


def send_to_outbox(message: dict[str, Any], data_dir: Path, name: str) -> None:
    """Write the message as a JSON file. `name` is stable, so a resend overwrites.

    Raises OSError if the file cannot be written.
    """
    outbox = data_dir / "outbox"
    outbox.mkdir(exist_ok=True)
    partial = outbox / f".{name}.tmp"
    partial.write_text(json.dumps(message, indent=2), encoding="utf-8")
    os.replace(partial, outbox / f"{name}.json")


def find_sender(name: str) -> Sender:
    """The function MAIL_SENDER names. Raises SettingsError if there is none."""
    if name == "file":
        return send_to_outbox
    module, _, function = name.partition(":")
    try:
        sender: Sender = getattr(importlib.import_module(module), function)
    except Exception as error:  # importing someone else's module can raise anything
        raise SettingsError(f"MAIL_SENDER {name!r} cannot be loaded: {error}") from error
    if not callable(sender):
        raise SettingsError(f"MAIL_SENDER {name!r} is not a function")
    return sender
