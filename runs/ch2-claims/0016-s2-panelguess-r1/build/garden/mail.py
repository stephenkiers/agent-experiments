"""Outgoing email: the wording, and getting it delivered.

A mail is first queued in the database, in the same transaction as whatever
caused it, and removed once delivered. So a failing mail command never stops a
claim action, and nothing is lost if the server restarts.
"""

import json
import logging
import os
import signal
import subprocess
import time
import uuid

from .fields import pounds

SIGN_OFF = "\n\nThe garden group expenses service"
COMMAND_TIMEOUT = 30
LONGEST_RETRY_WAIT = 30


def queue(db, member, kind, subject, body):
    db.execute(
        "INSERT INTO mail (member_id, kind, recipient, subject, body) VALUES (?, ?, ?, ?, ?)",
        (member["id"], kind, member["email"], subject, body + SIGN_OFF),
    )


def drop_login_mail(db, member_id):
    """Forget unsent login links that no longer work."""
    db.execute("DELETE FROM mail WHERE member_id = ? AND kind = 'login'", (member_id,))


# Wording -------------------------------------------------------------------

def login_link(db, member, link, minutes):
    queue(db, member, "login", "Your login link",
          f"Use this link to log in. It works once, for {minutes} minutes.\n\n{link}")


def _summary(claim):
    return f"claim {claim['id']} (£{pounds(claim['amount'])}, {claim['description']})"


def claim_approved(db, member, claim):
    queue(db, member, "approved", f"Claim {claim['id']} approved",
          f"Your {_summary(claim)} has been approved. It will be paid soon.")


def claim_rejected(db, member, claim, reason):
    queue(db, member, "rejected", f"Claim {claim['id']} turned down",
          f"Your {_summary(claim)} has been turned down.\n\nReason: {reason}\n\n"
          "You can correct it and send it again.")


def claim_paid(db, member, claim):
    queue(db, member, "paid", f"Claim {claim['id']} paid",
          f"Your {_summary(claim)} was paid on {claim['paid_on']}.\n"
          f"Bank reference: {claim['reference']}")


def digest(db, treasurer, lines):
    queue(db, treasurer, "digest", f"Claims waiting for a decision: {len(lines)}",
          "These claims are waiting:\n\n" + "\n".join(lines))


def overdue(db, treasurer, claim, claimant, days):
    queue(db, treasurer, "overdue", f"Claim {claim['id']} is approved but not paid",
          f"The {_summary(claim)} from {claimant} was approved {days} days ago "
          "and has not been marked as paid.")


def role_change(db, person, what_happened):
    queue(db, person, "role", "Treasurer change", what_happened)


def settings_change(db, treasurer, changed_by, changes):
    queue(db, treasurer, "settings", "Claim settings changed",
          f"{changed_by} changed these settings:\n\n" + "\n".join(changes))


# Delivery ------------------------------------------------------------------

def _payload(row):
    return json.dumps({"to": row["recipient"], "subject": row["subject"],
                       "body": row["body"], "kind": row["kind"]}, ensure_ascii=False)


class Outbox:
    """Writes each mail as a JSON file in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self.folder = data_dir / "outbox"
        self.folder.mkdir(exist_ok=True)
        self.scratch = data_dir / "mail.tmp"

    def flush(self, db):
        """Call while holding the app lock."""
        for row in db.execute("SELECT * FROM mail ORDER BY id").fetchall():
            self.scratch.write_text(_payload(row), encoding="utf-8")
            # Renamed into place, so a half-written mail is never seen.
            os.replace(self.scratch, self.folder / f"{row['id']:08d}-{uuid.uuid4().hex[:8]}.json")
            with db:
                db.execute("DELETE FROM mail WHERE id = ?", (row["id"],))


class MailCommand:
    """Hands each mail to MAIL_COMMAND on standard input, retrying until it succeeds."""

    def __init__(self, command):
        self.command = command
        self._retry = {}  # mail id -> (earliest next try, wait before the one after)

    def send_due(self, db, lock):
        """Call without the lock: the command may be slow."""
        with lock:
            rows = db.execute("SELECT * FROM mail ORDER BY id").fetchall()
        for row in rows:
            next_try, wait = self._retry.get(row["id"], (0, 1))
            if time.monotonic() < next_try:
                continue
            with lock:
                if not db.execute("SELECT 1 FROM mail WHERE id = ?", (row["id"],)).fetchone():
                    continue  # cancelled in the meantime
            if self._run(_payload(row)):
                with lock, db:
                    db.execute("DELETE FROM mail WHERE id = ?", (row["id"],))
                self._retry.pop(row["id"], None)
            else:
                self._retry[row["id"]] = (time.monotonic() + wait,
                                          min(wait * 2, LONGEST_RETRY_WAIT))

    def _run(self, payload):
        try:
            process = subprocess.Popen(self.command, shell=True, stdin=subprocess.PIPE,
                                       start_new_session=True)
            try:
                process.communicate(payload.encode("utf-8"), timeout=COMMAND_TIMEOUT)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.communicate()
                logging.warning("Mail command timed out; will retry")
                return False
        except OSError as problem:
            logging.warning("Mail command could not run (%s); will retry", problem)
            return False
        if process.returncode != 0:
            logging.warning("Mail command exited with %s; will retry", process.returncode)
        return process.returncode == 0
