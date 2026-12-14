"""Outgoing email.

An email is first queued in the database, in the same transaction as the change
it reports, and written to DATA_DIR/outbox afterwards. So a change that is
rolled back sends nothing, and a crash does not lose the email.
"""

import json
import logging
import os
from pathlib import Path


def queue(db, recipient, subject, body, kind):
    db.execute(
        "INSERT INTO mail (recipient, subject, body, kind) VALUES (?, ?, ?, ?)",
        (recipient, subject, body, kind),
    )


class Outbox:
    def __init__(self, database, data_dir):
        self._database = database
        self._folder = Path(data_dir) / "outbox"
        self._folder.mkdir(exist_ok=True)
        # Files are written here first so no half-written email is ever visible.
        self._partial = Path(data_dir) / "outbox-partial.tmp"

    def flush(self):
        """Write out all queued email. Failures are retried on the next call."""
        try:
            with self._database.transaction() as db:
                for row in db.execute("SELECT * FROM mail ORDER BY id").fetchall():
                    self._write(row)
                    db.execute("DELETE FROM mail WHERE id = ?", (row["id"],))
        except OSError:
            logging.exception("could not write to the outbox; will retry")

    def _write(self, row):
        message = {
            "to": row["recipient"],
            "subject": row["subject"],
            "body": row["body"],
            "kind": row["kind"],
        }
        self._partial.write_text(json.dumps(message, indent=2), encoding="utf-8")
        os.replace(self._partial, self._folder / f"{row['id']:08d}-{row['kind']}.json")
