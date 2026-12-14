"""Outgoing email.  Each message ends up as one JSON file in DATA_DIR/outbox/.

Messages are queued in the database as part of the change that causes them, so
a crash can neither lose one nor send one for a change that was not saved.
"""

import json
import logging
import os


def queue(work, to, subject, body, kind, reply_to=()):
    message = {"to": to, "subject": subject, "body": body, "kind": kind}
    if reply_to:
        message["reply_to"] = list(reply_to)
    work.run("INSERT INTO mail_queue (message) VALUES (?)", json.dumps(message))


class Outbox:
    def __init__(self, data_dir):
        self.folder = data_dir / "outbox"
        self.partial = data_dir / "outbox.tmp"
        self.folder.mkdir(parents=True, exist_ok=True)

    def flush(self, db):
        """Write out everything queued.  Whatever fails is tried again later."""
        try:
            rows = db.execute("SELECT id, message FROM mail_queue ORDER BY id").fetchall()
            for row in rows:
                # Write elsewhere and rename, so no half-written file is ever seen.
                self.partial.write_text(row["message"], encoding="utf-8")
                os.replace(self.partial, self.folder / f"{row['id']:010d}.json")
                db.execute("DELETE FROM mail_queue WHERE id = ?", (row["id"],))
        except Exception:
            logging.exception("Could not write to the outbox; will try again")
