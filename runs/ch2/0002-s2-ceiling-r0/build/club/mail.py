"""Writing mail from templates, queueing it and sending it.

Mail is queued in the database in the same transaction as the change it reports, and
sent afterwards. So a failing mail service never undoes a sign-up.
"""

import importlib
import json
import logging
import os
import re
import string
import threading
import time

from .errors import StartupError

# Template file name -> the "kind" written on the mail.
KINDS = {
    "login": "login",
    "reminder": "reminder",
    "promoted": "place",
    "offer_held": "offer",
    "offer_open": "offer",
    "offer_gone": "gone",
    "trip_changed": "change",
    "trip_cancelled": "cancelled",
    "signed_up_for_you": "signup",
    "dropped_for_you": "dropout",
    "empty_place": "alert",
}
# Every $name a template may use. Those that do not apply are left empty.
FIELDS = ("club_name", "name", "trip", "when", "contacts", "link", "status",
          "claim_by", "free")
LOGIN_LINK = "https://club.example/login?token="


class Templates:
    def __init__(self, folder):
        self._templates = {}
        for name in KINDS:
            path = os.path.join(folder, name + ".txt")
            try:
                with open(path, encoding="utf-8") as handle:
                    first, _, body = handle.read().partition("\n")
                if not first.startswith("Subject:"):
                    raise ValueError("the first line must start with 'Subject:'")
                pair = (string.Template(first[len("Subject:"):].strip()),
                        string.Template(body.lstrip("\n")))
                for part in pair:  # catches misspelt $names now rather than at send time
                    part.substitute(dict.fromkeys(FIELDS, ""))
            except (OSError, ValueError, KeyError) as error:
                raise StartupError(f"Bad mail template {path}: {error}") from error
            self._templates[name] = pair

    def render(self, template, to, reply_to, values):
        subject, body = self._templates[template]
        filled = {**dict.fromkeys(FIELDS, ""), **values}
        return {
            "to": to,
            "subject": " ".join(subject.substitute(filled).split()),
            "body": body.substitute(filled),
            "kind": KINDS[template],
            "reply_to": reply_to,
        }


def redact(message):
    """Hide login tokens before a message is shown to anyone but its recipient."""
    if message["kind"] != "login":
        return message
    body = re.sub(r"(token=)[A-Za-z0-9_-]+", r"\1(hidden)", message["body"])
    return {**message, "body": body}


def load_sender(module_name):
    """The `send` function of the MAIL_SENDER module, or None to use the outbox."""
    if not module_name:
        return None
    try:
        send = importlib.import_module(module_name).send
    except Exception as error:
        raise StartupError(f"Cannot use MAIL_SENDER {module_name!r}: {error}") from error
    return send


class Outbox:
    """The default sender: one JSON file per message in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self.folder = os.path.join(data_dir, "outbox")
        self._partial = os.path.join(data_dir, "outbox.partial")
        os.makedirs(self.folder, exist_ok=True)

    def write(self, mail_id, message):
        # The name depends only on the queue id, so sending again after a crash
        # replaces the file instead of making a second one.
        with open(self._partial, "w", encoding="utf-8") as handle:
            json.dump(message, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(self._partial, os.path.join(self.folder, f"{mail_id:08d}.json"))


class Postman:
    """Sends queued mail on its own thread, so a slow mail service holds nobody up."""

    def __init__(self, db, outbox, custom_send=None):
        self.db = db
        self._send = ((lambda mail_id, message: custom_send(message)) if custom_send
                      else outbox.write)
        self._wake = threading.Event()
        self._sent = threading.Condition()
        self._done_up_to = 0
        self._busy_since = None
        self._thread = None

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def flush(self, wait=1.0):
        """Send what is queued, waiting a short while for it to happen."""
        if self._thread is None:  # not threaded (tests): send right here
            self.deliver()
            return
        row = self.db.one("SELECT MAX(id) AS id FROM mail WHERE status = 'pending'")
        if row["id"] is None:
            return
        self._wake.set()
        busy_since = self._busy_since
        if busy_since is not None and time.monotonic() - busy_since > wait:
            return  # the mail service is stuck: do not make everyone wait for it
        with self._sent:
            self._sent.wait_for(lambda: self._done_up_to >= row["id"], timeout=wait)

    def deliver(self):
        for row in self.db.all("SELECT * FROM mail WHERE status = 'pending' ORDER BY id"):
            self._busy_since = time.monotonic()
            try:
                self._send(row["id"], json.loads(row["message"]))
            except Exception as error:
                logging.warning("Mail %s could not be sent: %r", row["id"], error)
                self.db.run("UPDATE mail SET status = 'failed', error = ? WHERE id = ?",
                            f"{type(error).__name__}: {error}", row["id"])
            else:
                self.db.run("DELETE FROM mail WHERE id = ?", row["id"])
            self._busy_since = None
            with self._sent:
                self._done_up_to = max(self._done_up_to, row["id"])
                self._sent.notify_all()

    def _run(self):
        while True:
            self._wake.wait(timeout=0.5)
            self._wake.clear()
            try:
                self.deliver()
            except Exception:
                logging.exception("Sending mail failed")
