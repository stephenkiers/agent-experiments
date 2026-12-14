"""Getting mail out.

Mail is first queued in the database, in the same transaction as the change it
reports. It is then written to DATA_DIR/outbox/, or, if MAIL_COMMAND is set,
handed to that command as JSON on its standard input. Failures stay queued and
are tried again.
"""
import json
import logging
import os
import subprocess
import threading

RETRY_SECONDS = 60
COMMAND_TIMEOUT_SECONDS = 30


def queue(conn, to, subject, body, kind):
    conn.execute("INSERT INTO mail_queue (recipient, subject, body, kind) VALUES (?, ?, ?, ?)",
                 (to, subject, body, kind))


class Mailer:
    def __init__(self, db, data_dir, command=None):
        self.db = db
        self.command = command
        self.outbox = data_dir / "outbox"
        self.wake = threading.Event()
        if command:
            threading.Thread(target=self._send_forever, daemon=True).start()
        else:
            self.outbox.mkdir(exist_ok=True)

    def flush(self):
        """Call after committing. Never raises and never waits for MAIL_COMMAND."""
        if self.command:
            self.wake.set()
            return
        try:
            with self.db.lock:
                self._deliver(self._write_file)
        except Exception:
            logging.exception("could not write mail to the outbox; will retry")

    def _send_forever(self):
        while True:
            self.wake.wait(RETRY_SECONDS)
            self.wake.clear()
            try:
                self._deliver(self._run_command)
            except Exception:
                logging.exception("mail delivery failed; will retry")

    def _deliver(self, send):
        with self.db.lock:
            pending = self.db.conn.execute("SELECT * FROM mail_queue ORDER BY id").fetchall()
        for row in pending:
            message = {"to": row["recipient"], "subject": row["subject"],
                       "body": row["body"], "kind": row["kind"]}
            try:
                send(row["id"], message)
            except Exception:
                logging.exception("could not send mail %s; will retry", row["id"])
                continue
            with self.db.transaction() as conn:
                conn.execute("DELETE FROM mail_queue WHERE id = ?", (row["id"],))

    def _write_file(self, number, message):
        partial = self.outbox / f"{number:08d}.tmp"
        partial.write_text(json.dumps(message, indent=2), encoding="utf-8")
        os.replace(partial, self.outbox / f"{number:08d}.json")

    def _run_command(self, number, message):
        subprocess.run(self.command, shell=True, check=True, timeout=COMMAND_TIMEOUT_SECONDS,
                       input=json.dumps(message).encode("utf-8"))
