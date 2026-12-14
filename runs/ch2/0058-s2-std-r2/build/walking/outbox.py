"""Delivers queued mail as one JSON file each in DATA_DIR/outbox/."""

import json
import os
import threading
from pathlib import Path

from walking.store import Store

_BATCH = 100


class Outbox:
    def __init__(self, data_dir: Path, store: Store) -> None:
        """Raises OSError if the mail folders cannot be made."""
        self._store = store
        self._folder = data_dir / "outbox"
        self._staging = data_dir / "outbox-staging"
        self._folder.mkdir(parents=True, exist_ok=True)
        self._staging.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def deliver(self) -> None:
        """Write out all queued mail, oldest first.

        Mail leaves the queue only once its file is in place, and the file name
        comes from the queue id, so running this again after a failure is safe.
        Raises OSError if a file cannot be written, sqlite3.Error if the queue fails.
        """
        with self._lock:
            while True:
                with self._store.transaction() as tx:
                    batch = tx.queued_mail(_BATCH)
                if not batch:
                    return
                for mail_id, mail in batch:
                    name = f"{mail_id:010d}.json"
                    staged = self._staging / name
                    message = {
                        "to": mail.recipient,
                        "subject": mail.subject,
                        "body": mail.body,
                        "kind": mail.kind.value,
                    }
                    staged.write_text(json.dumps(message), encoding="utf-8")
                    os.replace(staged, self._folder / name)
                    with self._store.transaction() as tx:
                        tx.delete_mail(mail_id)
