"""The outbox.

There is no mail server: each email becomes a JSON file in DATA_DIR/outbox/.
Emails are first queued in the database, in the same transaction as the change
they report, and written out after it commits. So a refused or failed change
never sends mail, and a crash does not lose any.
"""

import json
import os
import secrets
import time


def queue(db, *, to, kind, subject, body, reply_to=""):
    message = {"to": to, "kind": kind, "subject": subject, "body": body}
    if reply_to:
        message["reply_to"] = reply_to
    # Named when queued, so writing it twice gives one file. Not a row number:
    # those repeat after a restore and could overwrite undelivered mail.
    name = f"{time.time_ns():020d}-{secrets.token_hex(4)}.json"
    db.execute(
        "INSERT INTO mail_queue (name, message) VALUES (?, ?)", (name, json.dumps(message))
    )


class Outbox:
    def __init__(self, database, data_dir):
        self.database = database
        self.directory = data_dir / "outbox"
        self.scratch = data_dir / "outbox.tmp"
        self.directory.mkdir(exist_ok=True)

    def flush(self):
        # One transaction per email: a failure part way through must not leave
        # already written emails queued, to be sent again.
        while True:
            with self.database.transaction() as db:
                row = db.execute("SELECT * FROM mail_queue ORDER BY id LIMIT 1").fetchone()
                if row is None:
                    return
                # Write elsewhere, then rename, so nothing reads half a file.
                self.scratch.write_text(row["message"], encoding="utf-8")
                os.replace(self.scratch, self.directory / (row["name"] or f"{row['id']:08d}.json"))
                db.execute("DELETE FROM mail_queue WHERE id = ?", (row["id"],))
