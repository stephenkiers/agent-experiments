"""Ways of sending mail, chosen by the MAIL_SENDER setting.

A sender is a class taking the data folder, with a send(message) method that
raises an exception if the message could not be sent. `message` is a dict with
id, to, subject, body, kind and sometimes reply_to (a list). To use a real mail
service, write such a class and set MAIL_SENDER=your_module:YourClass.
Set `local = True` only if sending is instant, so requests can wait for it.
"""

import importlib
import json
import os


class OutboxSender:
    """Writes each email as a JSON file in DATA_DIR/outbox/."""

    local = True

    def __init__(self, data_dir):
        self.folder = data_dir / "outbox"

    def send(self, message):
        self.folder.mkdir(parents=True, exist_ok=True)
        content = {key: value for key, value in message.items() if key != "id"}
        # The name depends only on the message, so sending it again after a
        # crash overwrites the file instead of making a second email.
        target = self.folder / f"{message['id']}.json"
        partial = target.with_suffix(".tmp")
        partial.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(partial, target)


def load_sender(name, data_dir):
    if name == "outbox":
        return OutboxSender(data_dir)
    module_name, separator, class_name = name.partition(":")
    if not separator:
        raise ValueError(f"MAIL_SENDER must be 'outbox' or 'module:Class', not {name!r}")
    return getattr(importlib.import_module(module_name), class_name)(data_dir)
