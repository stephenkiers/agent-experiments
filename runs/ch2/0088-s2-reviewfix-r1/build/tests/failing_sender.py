"""A mail sender for tests: fails while DATA_DIR/mail_down exists."""
from pathlib import Path
from typing import Any

from club.senders import send_to_outbox


def send(message: dict[str, Any], data_dir: Path, name: str) -> None:
    if (data_dir / "mail_down").exists():
        raise ConnectionError("the mail service is down")
    send_to_outbox(message, data_dir, name)
