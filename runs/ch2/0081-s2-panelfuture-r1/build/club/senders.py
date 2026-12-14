"""Ways of sending mail, chosen by the MAIL_SENDER setting.

To use a mail service: write a class with `__init__(self, data_dir)` and `send(self, message)`,
and add it to SENDERS. `message` has id, to, subject, body, kind and reply_to (a list).
`send` must raise an exception if the mail was not accepted (it is then tried again later), and
must give up after a few seconds rather than hang. Nothing else needs to change.
"""
import json
from pathlib import Path

from .files import write_atomically


class Outbox:
    """Writes each email as a JSON file in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)

    def send(self, message):
        folder = self.data_dir / "outbox"
        folder.mkdir(exist_ok=True)
        content = {key: message[key] for key in ("to", "subject", "body", "kind", "reply_to")}
        # The same message always gets the same name, so sending it again cannot duplicate it.
        write_atomically(folder / f"{message['id']}.json", json.dumps(content, indent=2),
                         scratch_dir=self.data_dir)


SENDERS = {"outbox": Outbox}


def create(name, data_dir):
    if name not in SENDERS:
        raise SystemExit(f"unknown MAIL_SENDER {name!r}; choose from: {', '.join(SENDERS)}")
    return SENDERS[name](data_dir)
