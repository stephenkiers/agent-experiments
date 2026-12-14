"""Sending email.

Messages are queued in the database in the same transaction as the change they
report, then delivered: to `DATA_DIR/outbox/` as JSON files or, when
MAIL_COMMAND is set, to that command on its standard input. A failed delivery
stays queued and is tried again.
"""

import json
import logging
import os
import signal
import subprocess
import time
from datetime import timedelta

from .clock import format_time

log = logging.getLogger(__name__)

COMMAND_TIMEOUT = 30    # seconds
LONGEST_RETRY_WAIT = 60  # seconds


class Mailer:
    def __init__(self, db, clock, data_dir, command=None):
        self.db = db
        self.clock = clock
        self.outbox = data_dir / "outbox"
        self.partial = data_dir / "outbox.partial"
        self.command = command

    def queue(self, to, subject, body, kind):
        self.db.run(
            "INSERT INTO mail_queue (recipient, subject, body, kind, queued_at) VALUES (?,?,?,?,?)",
            to, subject, body, kind, format_time(self.clock.now()),
        )

    def forget_unsent_login_links(self, to):
        self.db.run("DELETE FROM mail_queue WHERE kind = 'login' AND recipient = ?", to)

    def write_outbox(self):
        """Write queued mail to the outbox. Does nothing when a mail command is in use."""
        if self.command:
            return
        for row in self.db.all("SELECT * FROM mail_queue ORDER BY id"):
            name = f"{time.time_ns():020d}-{row['id']}.json"
            try:
                self.outbox.mkdir(exist_ok=True)
                self.partial.mkdir(exist_ok=True)
                # Write elsewhere then rename, so readers never see half a file.
                (self.partial / name).write_text(json.dumps(_message(row)), encoding="utf-8")
                os.replace(self.partial / name, self.outbox / name)
            except OSError:
                log.exception("Could not write mail to the outbox; will try again")
                return
            self.db.run("DELETE FROM mail_queue WHERE id = ?", row["id"])

    def send_with_command(self, lock):
        """Hand each due message to MAIL_COMMAND. The lock is not held while it runs."""
        with lock:
            # A login link that has expired is not worth delivering.
            stale = format_time(self.clock.now() - timedelta(minutes=30))
            self.db.run("DELETE FROM mail_queue WHERE kind = 'login' AND queued_at <= ?", stale)
            due = self.db.all("SELECT * FROM mail_queue WHERE retry_at <= ? ORDER BY id", time.time())
        for row in due:
            sent = self._run_command(json.dumps(_message(row)))
            with lock:
                if sent:
                    self.db.run("DELETE FROM mail_queue WHERE id = ?", row["id"])
                else:
                    wait = min(2 ** min(row["attempts"], 10), LONGEST_RETRY_WAIT)
                    self.db.run(
                        "UPDATE mail_queue SET attempts = attempts + 1, retry_at = ? WHERE id = ?",
                        time.time() + wait, row["id"],
                    )

    def _run_command(self, text):
        try:
            process = subprocess.Popen(
                self.command, shell=True, stdin=subprocess.PIPE, start_new_session=True
            )
            try:
                process.communicate(text.encode("utf-8"), timeout=COMMAND_TIMEOUT)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
        except OSError:
            log.exception("Could not run MAIL_COMMAND")
            return False
        if process.returncode != 0:
            log.warning("MAIL_COMMAND failed (status %s); will try again", process.returncode)
        return process.returncode == 0


def _message(row):
    return {"to": row["recipient"], "subject": row["subject"], "body": row["body"], "kind": row["kind"]}
