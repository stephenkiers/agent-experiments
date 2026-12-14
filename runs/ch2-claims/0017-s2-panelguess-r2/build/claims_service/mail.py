"""Outgoing mail.

Mail is queued in the database in the same transaction as the action that caused
it, so an action never fails because mail did, and unsent mail survives a
restart. Delivery is to DATA_DIR/outbox/, or to MAIL_COMMAND if that is set.
"""

import json
import os
import signal
import subprocess
import threading
import time
import traceback
import uuid

COMMAND_TIMEOUT = 30
MAX_RETRY_SECONDS = 60


def queue(ctx, member, kind, subject, body):
    """Queue one mail to a member row."""
    ctx.db.execute(
        "INSERT INTO mail (member_id, recipient, subject, body, kind, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (member["id"], member["email"], subject, body, kind, ctx.now.isoformat()),
    )


def cancel_login_mail(ctx, member_id):
    """A login link that no longer works is not worth delivering."""
    ctx.db.execute("DELETE FROM mail WHERE member_id = ? AND kind = 'login'", (member_id,))


class Mailer:
    def __init__(self, app, outbox, command):
        self.app = app
        self.outbox = outbox
        self.command = command
        self._wake = threading.Event()

    def start(self):
        # Only a mail command needs its own thread (see after_commit).
        if self.command:
            threading.Thread(target=self._loop, daemon=True).start()

    def after_commit(self):
        """Called, holding App.lock, after each request and each clock tick."""
        # Outbox files are quick, so write them before the request is answered.
        # A mail command may be slow, so it runs on the mail thread.
        if self.command:
            self._wake.set()
        else:
            self.deliver_waiting()

    def _loop(self):
        while True:
            self._wake.wait(0.5)
            self._wake.clear()
            try:
                self.deliver_waiting()
            except Exception:
                traceback.print_exc()

    def deliver_waiting(self):
        with self.app.lock:
            waiting = self.app.db.execute(
                "SELECT * FROM mail WHERE retry_at <= ? ORDER BY id", (time.time(),)
            ).fetchall()
        for row in waiting:
            with self.app.lock:
                # It may have been cancelled while earlier mail was being sent.
                if not self.app.db.execute("SELECT 1 FROM mail WHERE id = ?", (row["id"],)).fetchone():
                    continue
            message = {
                "to": row["recipient"],
                "subject": row["subject"],
                "body": row["body"],
                "kind": row["kind"],
            }
            try:
                if self.command:
                    self._run_command(message)  # not holding the lock
                else:
                    self._write_file(row["id"], message)
            except Exception as error:
                delay = min(2 ** min(row["attempts"], 10), MAX_RETRY_SECONDS)
                print(f"Mail {row['id']} not sent, retrying in {delay}s: {error}", flush=True)
                with self.app.lock:
                    self.app.db.execute(
                        "UPDATE mail SET attempts = attempts + 1, retry_at = ? WHERE id = ?",
                        (time.time() + delay, row["id"]),
                    )
            else:
                with self.app.lock:
                    self.app.db.execute("DELETE FROM mail WHERE id = ?", (row["id"],))

    def _write_file(self, mail_id, message):
        self.outbox.mkdir(parents=True, exist_ok=True)
        name = f"{mail_id:08d}-{uuid.uuid4().hex[:8]}"
        partial = self.outbox / f".{name}.tmp"
        partial.write_text(json.dumps(message, ensure_ascii=False, indent=2), encoding="utf-8")
        partial.replace(self.outbox / f"{name}.json")

    def _run_command(self, message):
        process = subprocess.Popen(
            self.command, shell=True, stdin=subprocess.PIPE, start_new_session=True
        )
        try:
            process.communicate(json.dumps(message).encode("utf-8"), timeout=COMMAND_TIMEOUT)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            raise
        if process.returncode != 0:
            raise RuntimeError(f"mail command exited with status {process.returncode}")
