"""Outgoing mail: queue it inside a transaction, then `flush` it to the outbox."""

import json
import logging
import os
import secrets
import time
from pathlib import Path


def queue(conn, recipient, kind, subject, body):
    filename = f"{time.time_ns()}-{secrets.token_hex(4)}.json"
    conn.execute(
        "INSERT INTO mail (filename, recipient, subject, body, kind) VALUES (?, ?, ?, ?, ?)",
        (filename, recipient, subject, body, kind),
    )


class Outbox:
    def __init__(self, db, data_dir):
        self._db = db
        self._directory = Path(data_dir) / "outbox"
        self._scratch = Path(data_dir) / "outbox.tmp"
        self._directory.mkdir(parents=True, exist_ok=True)

    def flush(self):
        """Write all queued mail. Anything that fails is retried next time."""
        try:
            with self._db.transaction() as conn:
                for row in conn.execute("SELECT * FROM mail ORDER BY id").fetchall():
                    self._write(row)
                    conn.execute("DELETE FROM mail WHERE id = ?", (row["id"],))
        except OSError:
            logging.exception("Could not write to the outbox; will retry")

    def _write(self, row):
        message = {
            "to": row["recipient"],
            "subject": row["subject"],
            "body": row["body"],
            "kind": row["kind"],
        }
        # Rename into place so a mail sender never sees half a file.
        self._scratch.write_text(json.dumps(message, ensure_ascii=False), encoding="utf-8")
        os.replace(self._scratch, self._directory / row["filename"])
