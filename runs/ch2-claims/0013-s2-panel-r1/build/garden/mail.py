"""Outgoing mail.

Messages are queued in the database in the same transaction as the change they
report, then delivered: to DATA_DIR/outbox/, or to MAIL_COMMAND if that is set.
A message that cannot be delivered stays queued and is tried again.
"""

import json
import logging
import os
import secrets
import subprocess
import threading
import time

RETRY_SECONDS = 60


def queue(db, to, kind, subject, body):
    message = {"to": to, "subject": subject, "body": body, "kind": kind}
    db.execute("INSERT INTO mail_queue (message) VALUES (?)", (json.dumps(message),))


class Sender:
    def __init__(self, db, lock, data_dir, command):
        self.db, self.lock, self.command = db, lock, command
        self.outbox = data_dir / "outbox"
        self.newest = 0  # highest message the command thread has been woken for
        self.wake = threading.Event()
        if command:
            # A slow mail command must not hold up requests, so it has its own thread.
            threading.Thread(target=self._run_command_loop, daemon=True).start()
        else:
            self.outbox.mkdir(exist_ok=True)

    def flush(self):
        """Call after committing, while holding the lock."""
        if self.command:
            # Only for new mail: failures wait for the retry interval.
            newest = self.db.execute("SELECT MAX(id) FROM mail_queue").fetchone()[0] or 0
            if newest > self.newest:
                self.newest = newest
                self.wake.set()
            return
        for row in self.db.execute("SELECT * FROM mail_queue ORDER BY id").fetchall():
            try:
                self._write(row["id"], row["message"])
            except OSError:
                logging.exception("could not write mail; will try again")
                return
            self._delivered(row["id"])

    def _write(self, number, message):
        name = f"{time.time_ns()}-{number:08d}-{secrets.token_hex(3)}"
        partial = self.outbox / f".{name}.tmp"
        partial.write_text(message, encoding="utf-8")
        os.replace(partial, self.outbox / f"{name}.json")

    def _delivered(self, number):
        with self.db:
            self.db.execute("DELETE FROM mail_queue WHERE id = ?", (number,))

    def _run_command_loop(self):
        while True:
            self.wake.wait(RETRY_SECONDS)
            self.wake.clear()
            with self.lock:
                rows = self.db.execute("SELECT * FROM mail_queue ORDER BY id").fetchall()
            for row in rows:
                try:
                    subprocess.run(self.command, shell=True, check=True, timeout=30,
                                   input=row["message"].encode("utf-8"))
                except (OSError, subprocess.SubprocessError) as error:
                    logging.error("MAIL_COMMAND failed, will try again: %s", type(error).__name__)
                    continue
                with self.lock:
                    self._delivered(row["id"])
