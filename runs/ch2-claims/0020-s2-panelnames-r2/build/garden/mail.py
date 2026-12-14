"""Outgoing email.

An email is first saved in the database, in the same transaction as the change
it reports, and handed over afterwards: to a JSON file in DATA_DIR/outbox/, or
to MAIL_COMMAND when that is set. It is retried until it gets there.
"""

import json
import os
import subprocess
import sys
import threading
import time

from .clock import format_time

COMMAND_TIMEOUT = 30  # seconds
LONGEST_RETRY_WAIT = 300  # seconds


def queue(conn, to, kind, subject, body, expires_at=None):
    message = {"to": to, "subject": subject, "body": body, "kind": kind}
    conn.execute(
        "INSERT INTO mail (message, expires_at) VALUES (?, ?)",
        (json.dumps(message), expires_at),
    )


class Mailer:
    def __init__(self, db, clock, data_dir, command):
        """`command` is a list of program and arguments, or None for the outbox."""
        self._db = db
        self._clock = clock
        self._command = command
        self._outbox = os.path.join(data_dir, "outbox")
        self._delivering = threading.Lock()
        self._wake = threading.Event()
        self._retries = {}  # mail id -> (not before, last wait)

    def start(self):
        if self._command:
            threading.Thread(target=self._run, daemon=True).start()
        else:
            os.makedirs(self._outbox, exist_ok=True)

    def flush(self):
        """Call after committing. Outbox files are written before this returns;
        the mail command runs in the background so that no request waits for it."""
        if self._command:
            self._wake.set()
        else:
            self._deliver_pending()

    def _run(self):
        while True:
            self._wake.wait(timeout=1)
            self._wake.clear()
            try:
                self._deliver_pending()
            except Exception as error:  # the thread must not die
                print(f"Mail delivery failed: {error}", file=sys.stderr)

    def _deliver_pending(self):
        with self._delivering:
            with self._db.transaction() as conn:
                pending = conn.execute("SELECT * FROM mail ORDER BY id").fetchall()
            for row in pending:
                self._deliver_one(row)

    def _deliver_one(self, row):
        not_before, wait = self._retries.get(row["id"], (0, 0))
        expired = row["expires_at"] and row["expires_at"] <= format_time(self._clock.now())
        if not expired:
            if time.monotonic() < not_before:
                return
            try:
                if self._command:
                    self._run_command(row["message"])
                else:
                    self._write_file(row["id"], row["message"])
            except (OSError, subprocess.SubprocessError) as error:
                wait = min(wait * 2 or 2, LONGEST_RETRY_WAIT)
                self._retries[row["id"]] = (time.monotonic() + wait, wait)
                print(f"Could not send mail {row['id']}, will retry: {error}", file=sys.stderr)
                return
        with self._db.transaction() as conn:
            conn.execute("DELETE FROM mail WHERE id = ?", (row["id"],))
        self._retries.pop(row["id"], None)

    def _run_command(self, message):
        subprocess.run(
            self._command,
            input=message.encode(),
            stdout=subprocess.DEVNULL,
            timeout=COMMAND_TIMEOUT,
            check=True,
        )

    def _write_file(self, mail_id, message):
        os.makedirs(self._outbox, exist_ok=True)
        path = os.path.join(self._outbox, f"{mail_id:08d}.json")
        # Write then rename, so nobody ever reads half a file.
        with open(path + ".tmp", "w", encoding="utf-8") as file:
            file.write(message)
        os.replace(path + ".tmp", path)
