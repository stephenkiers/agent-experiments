"""Outgoing email.

Messages are queued in the database as part of the change that causes them, and
written to DATA_DIR/outbox/ only once that change is saved. A refused request
therefore sends nothing, and a crash loses nothing.
"""

import json
import os
from datetime import datetime


class Mailer:
    def __init__(self, db, data_dir, config):
        self.db = db
        self.config = config
        self.outbox = data_dir / "outbox"
        self.outbox.mkdir(parents=True, exist_ok=True)

    def when(self, seconds):
        """A time as members should read it: club time, 24-hour clock."""
        local = datetime.fromtimestamp(seconds, self.config.zone)
        return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"

    def queue(self, to, kind, subject, body):
        message = {"to": to, "kind": kind, "subject": subject, "body": body}
        self.db.execute("INSERT INTO mail (payload) VALUES (?)", (json.dumps(message),))

    def flush(self):
        for row in self.db.execute("SELECT id, payload FROM mail ORDER BY id").fetchall():
            final = self.outbox / f"{row['id']:08d}.json"
            partial = final.with_suffix(".tmp")
            partial.write_text(row["payload"], encoding="utf-8")
            os.replace(partial, final)
            self.db.execute("DELETE FROM mail WHERE id = ?", (row["id"],))
