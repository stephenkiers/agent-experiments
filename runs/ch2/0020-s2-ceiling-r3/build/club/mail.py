"""Wording, queueing and sending of email.

Mail is queued in the same transaction as the change it reports, and sent after
that commits. So a failing mail service never undoes a sign-up, and a restart
neither loses mail nor sends a reminder twice.
"""
import importlib
import json
import logging
import os
import re
import string
import threading
import time
import uuid

from .clock import stored
from .errors import StartupError

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates")

# One template per kind of mail: templates/<kind>.txt
KINDS = (
    "login", "reminder", "promoted", "claim_offer", "open_offer", "place_taken",
    "trip_changed", "trip_cancelled", "signed_up", "waiting_listed", "dropped_out",
    "empty_place",
)
PLACEHOLDERS = {
    "name", "club_name", "trip", "when", "contacts", "link", "position",
    "deadline", "guests", "free",
}


def load_templates():
    templates = {}
    for kind in KINDS:
        path = os.path.join(TEMPLATE_DIR, kind + ".txt")
        try:
            with open(path, encoding="utf-8") as f:
                first, _, body = f.read().partition("\n")
        except (OSError, ValueError) as e:
            raise StartupError(f"Cannot read the mail template {path}: {e}")
        if not first.startswith("Subject:"):
            raise StartupError(f"{path} must begin with a line starting 'Subject:'.")
        subject = string.Template(first[len("Subject:"):].strip())
        body = string.Template(body.lstrip("\n"))
        for part in (subject, body):
            for match in part.pattern.finditer(part.template):
                word = match["named"] or match["braced"]
                if match["invalid"] is not None or (word and word not in PLACEHOLDERS):
                    raise StartupError(f"{path} uses a $ word that does not exist.")
        if kind == "login" and not re.search(r"\$\{?link\b", body.template):
            raise StartupError(f"{path} must contain $link.")
        templates[kind] = (subject, body)
    return templates


class OutboxSender:
    """The default sender: one JSON file per mail in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self.folder = os.path.join(data_dir, "outbox")
        os.makedirs(self.folder, exist_ok=True)

    def send(self, message):
        # Named after the mail's id, so sending again after a crash cannot duplicate it.
        temp = os.path.join(self.folder, f".{message['id']}.tmp")
        with open(temp, "w", encoding="utf-8") as f:
            json.dump(message, f, ensure_ascii=False, indent=2)
        os.replace(temp, os.path.join(self.folder, message["id"] + ".json"))


def load_sender(module_name, data_dir):
    """MAIL_SENDER names a module with send(message); empty means the outbox."""
    if not module_name:
        return OutboxSender(data_dir)
    try:
        module = importlib.import_module(module_name)
        if not callable(module.send):
            raise TypeError("send is not a function")
    except Exception as e:
        raise StartupError(f"Cannot use MAIL_SENDER {module_name!r}: {e}")
    return module


class Mailer:
    def __init__(self, db, clock, config, sender, templates):
        self.db = db
        self.clock = clock
        self.config = config
        self.sender = sender
        self.templates = templates
        self._sending = threading.Lock()

    def queue(self, conn, kind, to, reply_to, **values):
        values.setdefault("club_name", self.config["club_name"])
        subject, body = self.templates[kind]
        message = {
            "id": f"{time.time_ns()}-{uuid.uuid4().hex[:8]}",
            "to": to,
            "reply_to": reply_to,
            "kind": kind,
            # A subject is one line, whatever a trip has been called.
            "subject": " ".join(subject.safe_substitute(values).split()),
            "body": body.safe_substitute(values),
        }
        conn.execute("INSERT INTO mail (id, message) VALUES (?, ?)",
                     (message["id"], json.dumps(message)))

    def flush(self):
        """Send everything queued. Call outside any transaction.

        Requests wait for this, so a custom sender should use a timeout."""
        with self._sending:
            with self.db.transaction() as conn:
                rows = conn.execute(
                    "SELECT id, message FROM mail WHERE failed_at IS NULL ORDER BY id").fetchall()
            for row in rows:
                message = json.loads(row["message"])
                try:
                    self.sender.send(dict(message))
                except Exception as e:
                    logging.warning("Could not send %s mail: %s", message["kind"], e)
                    # A kept login link would let whoever reads the failures log in as them.
                    message["body"] = re.sub(r"token=[\w-]+", "token=(removed)", message["body"])
                    with self.db.transaction() as conn:
                        conn.execute(
                            "UPDATE mail SET message = ?, failed_at = ?, error = ? WHERE id = ?",
                            (json.dumps(message), stored(self.clock.now()), str(e) or type(e).__name__,
                             row["id"]))
                else:
                    with self.db.transaction() as conn:
                        conn.execute("DELETE FROM mail WHERE id = ?", (row["id"],))

    def failures(self, conn):
        rows = conn.execute("SELECT * FROM mail WHERE failed_at IS NOT NULL ORDER BY id")
        return [{**json.loads(r["message"]), "failed_at": self.clock.local(r["failed_at"]),
                 "error": r["error"]} for r in rows]
