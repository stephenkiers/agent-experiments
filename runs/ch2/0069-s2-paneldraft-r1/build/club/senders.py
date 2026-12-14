"""Ways of getting a message out. Choose one with the MAIL_SENDER setting.

To move to a real mail service, add a class here with a send(message) method that
raises if the message was not accepted (give network calls a timeout), and list
it in SENDERS. Nothing else needs to change.

A message is a dict: id, created_at, to, subject, body, kind, and, for mail
about a trip, reply_to (a list of addresses).
"""
import json
import os
from pathlib import Path


class OutboxSender:
    """Writes each message as a JSON file in DATA_DIR/outbox/."""

    # Quick enough to run before a request is answered. Leave False for a
    # network service, which is then handled in the background.
    immediate = True

    def __init__(self, data_dir):
        self._outbox = Path(data_dir) / "outbox"

    def send(self, message):
        self._outbox.mkdir(exist_ok=True)
        content = {k: v for k, v in message.items() if k not in ("id", "created_at")}
        # The name depends only on the message, so sending it again after a crash
        # overwrites the file instead of making a second copy.
        target = self._outbox / f"{int(message['created_at'])}-{message['id']}.json"
        partial = target.with_suffix(".tmp")
        partial.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(partial, target)


SENDERS = {"outbox": OutboxSender}


def make_sender(name, data_dir):
    if name not in SENDERS:
        raise SystemExit(f"Unknown MAIL_SENDER {name!r}. Choose from: {', '.join(SENDERS)}")
    return SENDERS[name](data_dir)
