"""Outgoing email.

A mail is first queued in the database, in the same transaction as the change it
reports, and delivered after that commits. One that fails stays queued and is
tried again.
"""
import json
import os
import secrets
import subprocess
import sys
import threading
from pathlib import Path

COMMAND_TIMEOUT_SECONDS = 30


def queue(db, to, kind, subject, body):
    message = {"to": to, "subject": subject, "body": body, "kind": kind}
    db.execute("INSERT INTO mail_queue (message) VALUES (?)", (json.dumps(message),))


class Sender:
    def __init__(self, database, data_dir, command=None):
        self.database = database
        self.data_dir = Path(data_dir)
        self.command = command
        self.lock = threading.Lock()  # so that one mail is never sent twice at once

    def newest(self):
        with self.database.transaction() as db:
            return db.execute("SELECT COALESCE(MAX(id), 0) FROM mail_queue").fetchone()[0]

    def deliver(self, after=0):
        """Send what is queued with a number above `after`.

        On return each of those has been sent, by us or by another thread, unless
        sending it failed. Must not be called inside a database transaction.
        """
        with self.database.transaction() as db:
            numbers = [r[0] for r in db.execute(
                "SELECT id FROM mail_queue WHERE id > ? ORDER BY id", (after,))]
        for number in numbers:
            with self.lock:
                self._deliver_one(number)

    def _deliver_one(self, number):
        with self.database.transaction() as db:
            row = db.execute("SELECT message FROM mail_queue WHERE id = ?", (number,)).fetchone()
        if not row:
            return  # another thread got there first
        try:
            self._send(number, row["message"])
        except (OSError, subprocess.SubprocessError) as error:
            print(f"mail {number} not sent, will retry: {error}", file=sys.stderr)
            return
        with self.database.transaction() as db:
            db.execute("DELETE FROM mail_queue WHERE id = ?", (number,))

    def _send(self, number, message):
        if self.command:
            subprocess.run(self.command, shell=True, input=message.encode(), check=True,
                           timeout=COMMAND_TIMEOUT_SECONDS)
            return
        outbox = self.data_dir / "outbox"
        outbox.mkdir(exist_ok=True)
        name = f"{number:08d}-{secrets.token_hex(4)}.json"
        # Written elsewhere first, so nobody reading the outbox sees half a file.
        partial = self.data_dir / (name + ".part")
        partial.write_text(message)
        os.replace(partial, outbox / name)
