"""Outgoing mail: one JSON file per email in DATA_DIR/outbox/.

Messages are first saved in the database along with the change that caused them,
then written out, so a crash cannot lose one or send one for a change that was
never saved.
"""
import json
import os
from pathlib import Path


class Outbox:
    def __init__(self, conn, data_dir: Path):
        self._db = conn
        self._dir = data_dir / "outbox"
        self._tmp = data_dir / "outbox.tmp"
        self._dir.mkdir(exist_ok=True)

    def queue(self, to: str, kind: str, subject: str, body: str):
        message = {"to": to, "kind": kind, "subject": subject, "body": body}
        self._db.execute("INSERT INTO outbox (message) VALUES (?)", (json.dumps(message),))

    def flush(self):
        for row in self._db.execute("SELECT id, message FROM outbox ORDER BY id").fetchall():
            # Written elsewhere first, so nobody reads a half-written email.
            self._tmp.write_text(row["message"], encoding="utf-8")
            os.replace(self._tmp, self._dir / f"{row['id']:08d}.json")
            with self._db:
                self._db.execute("DELETE FROM outbox WHERE id = ?", (row["id"],))
