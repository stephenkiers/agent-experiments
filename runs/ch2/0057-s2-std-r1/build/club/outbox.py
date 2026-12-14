"""Sends queued email by writing one JSON file each to ``DATA_DIR/outbox/``."""

import json
import os
from pathlib import Path

from club.models import Email
from club.store import Database

_BATCH = 500


class Outbox:
    def __init__(self, database: Database, data_dir: Path) -> None:
        """Create the outbox folder. Raises OSError if it cannot be made."""
        self._database = database
        self._folder = data_dir / "outbox"
        self._folder.mkdir(parents=True, exist_ok=True)

    def flush(self) -> None:
        """Write every queued email, oldest first.

        Safe to repeat: a file is named after its queue entry, so writing it again
        replaces it. Raises OSError or sqlite3.Error; unsent email stays queued.
        """
        while True:
            with self._database.transaction() as records:
                batch = records.queued_emails(_BATCH)
                for email_id, email in batch:
                    self._write(email_id, email)
                    records.delete_queued_email(email_id)
            if len(batch) < _BATCH:
                return

    def _write(self, email_id: int, email: Email) -> None:
        content = {
            "to": email.to,
            "subject": email.subject,
            "body": email.body,
            "kind": email.kind.value,
        }
        partial = self._folder / f"{email_id:012d}.partial"
        partial.write_text(json.dumps(content), encoding="utf-8")
        os.replace(partial, self._folder / f"{email_id:012d}.json")
