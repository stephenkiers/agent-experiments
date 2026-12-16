"""Writing, queueing and sending mail.

A mail is queued in the same transaction as the change it reports, and sent
afterwards by one background thread. So a change never fails because mail does,
and no mail is lost if the server stops. Failed mail stays in the queue.
"""

import importlib
import json
import logging
import os
import re
import string
import threading

from .errors import SetupError

# Each kind of mail, and the values its template may use besides the common ones.
COMMON = {"club_name", "name", "contacts"}
TRIP = {"trip", "when"}
KINDS = {
    "login": {"link"},
    "reminder": TRIP | {"guests"},
    "moved_up": TRIP,
    "offer_held": TRIP | {"claim_by"},
    "offer_open": TRIP,
    "place_gone": TRIP,
    "trip_cancelled": TRIP,
    "reopened": TRIP,
    "trip_changed": TRIP | {"old_trip", "old_when"},
    "signed_up_for_you": TRIP | {"guests"},
    "waiting_list_for_you": TRIP | {"position"},
    "dropped_out_for_you": TRIP,
    "empty_place": TRIP | {"free"},
}


def load_templates(folder):
    """Read templates/<kind>.txt: a "Subject:" line, a blank line, the body."""
    templates = {}
    for kind, extra in KINDS.items():
        path = os.path.join(folder, f"{kind}.txt")
        try:
            with open(path, encoding="utf-8-sig") as handle:
                text = handle.read()
        except (OSError, ValueError) as error:
            raise SetupError(f"The mail template {kind}.txt cannot be read ({error}).")
        first, _, body = text.partition("\n")
        if not first.startswith("Subject:"):
            raise SetupError(f'The mail template {kind}.txt must start with a "Subject:" line.')
        subject = string.Template(first[len("Subject:"):].strip())
        body = string.Template(body.lstrip("\n"))
        sample = dict.fromkeys(COMMON | extra, "")
        try:
            subject.substitute(sample)
            body.substitute(sample)
        except (KeyError, ValueError) as error:
            raise SetupError(f"The mail template {kind}.txt uses an unknown placeholder: {error}.")
        templates[kind] = (subject, body)
    return templates


class OutboxSender:
    """The default sender: one JSON file per mail in DATA_DIR/outbox."""

    def __init__(self, data_dir):
        self.folder = os.path.join(data_dir, "outbox")
        os.makedirs(self.folder, exist_ok=True)

    def send(self, message, name):
        path = os.path.join(self.folder, f"{name}.json")
        with open(path + ".tmp", "w", encoding="utf-8") as handle:
            json.dump(message, handle, ensure_ascii=False, indent=2)
        os.replace(path + ".tmp", path)


def load_sender(module_name, data_dir):
    """Return a function (message, unique_name) that sends one mail."""
    if not module_name:
        return OutboxSender(data_dir).send
    try:
        send = importlib.import_module(module_name).send
    except Exception as error:
        raise SetupError(f"The mail sender {module_name!r} cannot be loaded ({error}).")
    return lambda message, name: send(message)


class Mailer:
    def __init__(self, store, templates, send):
        self.store = store
        self.templates = templates
        self._send = send
        self._wake = threading.Event()
        self._progress = threading.Condition()
        self._done_up_to = 0

    def queue(self, kind, recipient, reply_to, now, values):
        subject, body = self.templates[kind]
        self.store.run(
            "INSERT INTO mail (at, kind, recipient, subject, body, reply_to)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            now, kind, recipient,
            " ".join(subject.substitute(values).split()),
            body.substitute(values),
            json.dumps(reply_to),
        )

    def start(self):
        threading.Thread(target=self._work, daemon=True).start()
        self._wake.set()  # send anything left over from last time

    def flush(self, timeout=5):
        """Wake the sender and wait (not for ever) for what is queued now."""
        row = self.store.one("SELECT MAX(id) AS id FROM mail WHERE error IS NULL")
        if row["id"] is None:
            return
        self._wake.set()
        with self._progress:
            self._progress.wait_for(lambda: self._done_up_to >= row["id"], timeout)

    def _work(self):
        while True:
            self._wake.wait()
            self._wake.clear()
            try:
                self.send_pending()
            except Exception:
                logging.exception("The mail queue could not be processed")

    def send_pending(self):
        instance = self.store.meta("instance")
        for row in self.store.all("SELECT * FROM mail WHERE error IS NULL ORDER BY id"):
            message = {
                "to": row["recipient"],
                "subject": row["subject"],
                "body": row["body"],
                "kind": row["kind"],
                "reply_to": json.loads(row["reply_to"]),
            }
            try:
                self._send(message, f"{row['id']:08d}-{instance}")
            except BaseException as error:  # whatever a swapped-in sender raises
                body = row["body"]
                if row["kind"] == "login":  # organisers read failures; hide the link
                    body = re.sub(r"token=[\w-]+", "token=(hidden)", body)
                self.store.run(
                    "UPDATE mail SET error = ?, body = ? WHERE id = ?",
                    f"{type(error).__name__}: {error}", body, row["id"],
                )
            else:
                self.store.run("DELETE FROM mail WHERE id = ?", row["id"])
            with self._progress:
                self._done_up_to = row["id"]
                self._progress.notify_all()
