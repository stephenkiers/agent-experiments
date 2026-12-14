"""Delivers queued mail as one JSON file each in DATA_DIR/outbox/."""

import json
import os
from pathlib import Path

from club.models import Mail
from club.store import Store

_BATCH = 500


class Mailbox:
    def __init__(self, data_dir: Path, store: Store) -> None:
        """Raises OSError if the outbox folder cannot be created."""
        self._outbox = data_dir / "outbox"
        self._partial = data_dir / "outbox.partial"
        self._outbox.mkdir(parents=True, exist_ok=True)
        self._store = store

    def deliver(self) -> None:
        """Write every queued mail.

        A file is named after its queue number, so repeating a delivery that was
        interrupted overwrites rather than duplicates. Raises OSError or sqlite3.Error;
        undelivered mail stays queued.
        """
        while True:
            with self._store.transaction() as tx:
                batch = tx.queued_mail(_BATCH)
                for mail_id, mail in batch:
                    self._write(mail_id, mail)
                    tx.unqueue_mail(mail_id)
            if len(batch) < _BATCH:
                return

    def _write(self, mail_id: int, mail: Mail) -> None:
        content = {
            "to": mail.to,
            "subject": mail.subject,
            "body": mail.body,
            "kind": mail.kind.value,
        }
        self._partial.write_text(json.dumps(content), encoding="utf-8")
        os.replace(self._partial, self._outbox / f"{mail_id:012d}.json")
