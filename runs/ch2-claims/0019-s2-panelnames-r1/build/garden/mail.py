"""Delivers queued emails: to DATA_DIR/outbox/, or to MAIL_COMMAND if that is set."""
import json
import logging
import os
import shlex
import signal
import subprocess
import threading
from datetime import timedelta

from .clock import stamp
from .files import write_json

log = logging.getLogger("garden")
TIMEOUT_SECONDS = 30
RETRY_AFTER = timedelta(seconds=60)
AT_ONCE = 8


class Mailer:
    def __init__(self, app, command):
        self.app = app
        self.command = shlex.split(command or "")
        self.outbox = os.path.join(app.data_dir, "outbox")
        self.sending = set()
        os.makedirs(self.outbox, exist_ok=True)

    def deliver(self):
        """Send whatever is due. Call with the app lock held."""
        now = self.app.clock.now()
        # The second test stops mail being stranded if the clock is set back.
        due = self.app.db.execute(
            "SELECT * FROM mail WHERE next_attempt <= ? OR next_attempt > ? ORDER BY id",
            (stamp(now), stamp(now + RETRY_AFTER))).fetchall()
        for row in due:
            message = {"to": row["recipient"], "subject": row["subject"],
                       "body": row["body"], "kind": row["kind"]}
            if not self.command:
                self._to_outbox(row["id"], message, now)
            elif row["id"] not in self.sending and len(self.sending) < AT_ONCE:
                # In the background, so a slow mail service does not hold up the screens.
                self.sending.add(row["id"])
                threading.Thread(target=self._to_command, args=(row["id"], message, now),
                                 daemon=True).start()

    def _to_outbox(self, mail_id, message, started):
        try:
            write_json(os.path.join(self.outbox, f"{mail_id:08d}.json"), message, self.app.data_dir)
        except OSError:
            log.exception("Could not write email %s to the outbox", mail_id)
            self._finished(mail_id, False, started)
        else:
            self._finished(mail_id, True, started)

    def _to_command(self, mail_id, message, started):
        sent = False
        try:
            sent = self._run(json.dumps(message).encode("utf-8"))
        except Exception:
            log.exception("MAIL_COMMAND could not be run")
        finally:
            with self.app.lock:
                self.sending.discard(mail_id)
                self._finished(mail_id, sent, started)

    def _run(self, payload):
        process = subprocess.Popen(self.command, stdin=subprocess.PIPE, start_new_session=True)
        try:
            process.communicate(payload, timeout=TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            log.warning("MAIL_COMMAND took more than %s seconds", TIMEOUT_SECONDS)
            return False
        if process.returncode != 0:
            log.warning("MAIL_COMMAND failed with exit status %s", process.returncode)
        return process.returncode == 0

    def _finished(self, mail_id, sent, started):
        with self.app.db:
            if sent:
                self.app.db.execute("DELETE FROM mail WHERE id = ?", (mail_id,))
            else:
                self.app.db.execute("UPDATE mail SET next_attempt = ? WHERE id = ?",
                                    (stamp(started + RETRY_AFTER), mail_id))
