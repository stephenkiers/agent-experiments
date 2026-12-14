"""Outgoing email: one JSON file per message in DATA_DIR/outbox/."""

import json
import os
import sqlite3
import sys


def queue(db, to, kind, subject, body):
    message = {"to": to, "kind": kind, "subject": subject, "body": body}
    db.execute("INSERT INTO pending_mail (message) VALUES (?)", (json.dumps(message),))


class Outbox:
    def __init__(self, data_dir):
        self.folder = data_dir / "outbox"
        self.staging = data_dir / "outbox-staging"  # so no half-written file is ever seen
        self.folder.mkdir(parents=True, exist_ok=True)
        self.staging.mkdir(parents=True, exist_ok=True)

    def flush(self, db):
        """Write queued mail. Anything that fails stays queued for the next try."""
        try:
            for row in db.execute("SELECT id, message FROM pending_mail ORDER BY id").fetchall():
                name = f"{row['id']:08d}.json"
                draft = self.staging / f"{os.getpid()}-{name}"  # the importer may run too
                draft.write_text(row["message"], "utf-8")
                os.replace(draft, self.folder / name)
                db.execute("DELETE FROM pending_mail WHERE id = ?", (row["id"],))
        except (OSError, sqlite3.Error) as error:
            print(f"Could not write mail, will retry: {error}", file=sys.stderr)
