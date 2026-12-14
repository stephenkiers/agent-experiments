"""Outgoing email.

Mail is queued in the database in the same transaction as the change it reports,
then delivered: to `DATA_DIR/outbox/`, or to MAIL_COMMAND if that is set. It
stays queued until delivery succeeds.
"""
import json
import os
import signal
import subprocess
import sys
import threading
import time

COMMAND_TIMEOUT = 30
MAX_RETRY_DELAY = 60


def queue(db, recipient, subject, body, kind, login_member_id=None):
    db.execute(
        "INSERT INTO mail (recipient, subject, body, kind, member_id) VALUES (?, ?, ?, ?, ?)",
        (recipient, subject, body, kind, login_member_id))


def cancel_login_mail(db, member_id):
    """Drop unsent login links that no longer work."""
    db.execute("DELETE FROM mail WHERE member_id = ?", (member_id,))


class Mailer:
    def __init__(self, app, data_dir, command):
        self.app = app
        self.command = command
        self.outbox = os.path.join(data_dir, "outbox")
        self._delivering = threading.Lock()
        self._retry = {}  # mail id -> (not before, delay); forgotten on restart
        if not command:
            os.makedirs(self.outbox, exist_ok=True)

    def after_change(self):
        """Call once a change is committed.

        Outbox files are written before the reply goes out. The mail command
        may be slow, so it is left to the background thread.
        """
        if not self.command:
            self.deliver()

    def deliver(self):
        with self._delivering:
            with self.app.lock:
                rows = self.app.db.execute("SELECT * FROM mail ORDER BY id").fetchall()
            for row in rows:
                not_before, delay = self._retry.get(row["id"], (0, 0.5))
                if time.monotonic() < not_before:
                    continue
                message = {"to": row["recipient"], "subject": row["subject"],
                           "body": row["body"], "kind": row["kind"]}
                try:
                    if self.command:
                        self._run_command(message)
                    else:
                        self._write_file(row["id"], message)
                except (OSError, subprocess.SubprocessError) as error:
                    delay = min(delay * 2, MAX_RETRY_DELAY)
                    self._retry[row["id"]] = (time.monotonic() + delay, delay)
                    print(f"mail {row['id']} not sent, will retry: {error}", file=sys.stderr)
                    continue
                self._retry.pop(row["id"], None)
                with self.app.transaction() as db:
                    db.execute("DELETE FROM mail WHERE id = ?", (row["id"],))

    def _write_file(self, mail_id, message):
        path = os.path.join(self.outbox, f"{mail_id:08d}.json")
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(message, f, ensure_ascii=False, indent=2)
        os.replace(path + ".tmp", path)

    def _run_command(self, message):
        process = subprocess.Popen(self.command, shell=True, stdin=subprocess.PIPE,
                                   start_new_session=True)
        try:
            process.communicate(json.dumps(message).encode(), timeout=COMMAND_TIMEOUT)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            raise
        if process.returncode != 0:
            raise subprocess.CalledProcessError(process.returncode, self.command)
