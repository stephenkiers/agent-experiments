"""Writing emails from templates, and sending them.

An email is first added to the queue in the data file, in the same change as the
thing it is about. A background thread then hands it to the sender. So a failing
mail service never undoes a sign-up, and a restart does not lose unsent mail.
"""

import importlib
import json
import logging
import os
import re
import string
import threading

from . import clock
from .errors import StartupError

# Every kind of mail, and what its template may use besides the common fields.
COMMON_FIELDS = {"club_name", "name", "contacts"}
TRIP_FIELDS = {"trip_title", "trip_time"}
KINDS = {
    "login": {"link"},
    "reminder": TRIP_FIELDS,
    "moved_up": TRIP_FIELDS,
    "offer": TRIP_FIELDS | {"claim_by"},
    "open_offer": TRIP_FIELDS,
    "offer_gone": TRIP_FIELDS,
    "signed_up": TRIP_FIELDS | {"standing"},
    "dropped_out": TRIP_FIELDS,
    "trip_changed": TRIP_FIELDS,
    "trip_cancelled": TRIP_FIELDS,
    "empty_place": TRIP_FIELDS | {"empty_places", "waiting_count"},
}
REQUIRED_FIELDS = {"login": {"link"}}

LOGIN_LINK = "https://club.example/login?token="


class Templates:
    """templates/<kind>.txt: a "Subject:" line, a blank line, then the body."""

    def __init__(self, folder):
        self._templates = {}
        for kind, fields in KINDS.items():
            self._templates[kind] = self._load(
                os.path.join(folder, f"{kind}.txt"), fields | COMMON_FIELDS,
                REQUIRED_FIELDS.get(kind, set()))

    @staticmethod
    def _load(path, allowed, required):
        try:
            with open(path, encoding="utf-8-sig") as handle:
                text = handle.read()
        except (OSError, ValueError) as error:
            raise StartupError(f"Cannot read the mail template {path}: {error}")
        first, _, body = text.partition("\n")
        if not first.startswith("Subject:"):
            raise StartupError(f"{path} must begin with a 'Subject:' line.")
        subject = string.Template(first[len("Subject:"):].strip())
        body = string.Template(body.lstrip("\n"))
        used = set()
        for template in (subject, body):
            for match in template.pattern.finditer(template.template):
                if match.group("invalid") is not None:
                    raise StartupError(f"{path} has a stray '$'; write '$$' for a dollar sign.")
                name = match.group("named") or match.group("braced")
                if name:
                    used.add(name)
        if used - allowed:
            raise StartupError(f"{path} uses unknown field '${min(used - allowed)}'.")
        if required - used:
            raise StartupError(f"{path} must include '${min(required - used)}'.")
        return subject, body

    def render(self, kind, fields):
        subject, body = self._templates[kind]
        return subject.substitute(fields), body.substitute(fields)


def enqueue(state, to, kind, subject, body, reply_to):
    state["mail_queue"].append({
        "id": state["next_mail_id"],
        "to": to,
        "subject": subject,
        "body": body,
        "kind": kind,
        "reply_to": reply_to,
    })
    state["next_mail_id"] += 1


def without_secrets(message):
    """A copy that is safe for organisers to read: no usable login link."""
    return dict(message, body=hide_login_links(message["body"]))


def hide_login_links(text):
    return re.sub(re.escape(LOGIN_LINK) + r"[\w-]+", "(login link removed)", text)


class OutboxSender:
    """The default sender: one JSON file per email in DATA_DIR/outbox/."""

    def __init__(self, data_dir):
        self._folder = os.path.join(data_dir, "outbox")
        os.makedirs(self._folder, exist_ok=True)

    def __call__(self, message):
        # Named after the message, so a re-send after a crash overwrites the same file.
        name = f"{message['id']:08d}-{message['kind']}"
        temporary = os.path.join(self._folder, name + ".tmp")
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(message, handle, indent=2)
        os.replace(temporary, os.path.join(self._folder, name + ".json"))


def load_sender(module_name, data_dir):
    """MAIL_SENDER names a module with send(message); otherwise use the outbox."""
    if not module_name:
        return OutboxSender(data_dir)
    try:
        return importlib.import_module(module_name).send
    except Exception as error:
        raise StartupError(f"Cannot use MAIL_SENDER '{module_name}': {error}")


class Mailer(threading.Thread):
    """Sends queued mail in order, one at a time."""

    def __init__(self, store, clock_, send):
        super().__init__(name="mailer", daemon=True)
        self._store = store
        self._clock = clock_
        self._send = send
        self._wake = threading.Event()
        self._progress = threading.Condition()

    def wake(self):
        self._wake.set()

    def wait_for(self, mail_id, timeout):
        """Wait (briefly) until everything up to mail_id has been dealt with."""
        self.wake()
        with self._progress:
            self._progress.wait_for(lambda: not self._pending(mail_id), timeout)

    def _pending(self, mail_id):
        with self._store.transaction() as state:
            queue = state["mail_queue"]
            return bool(queue) and queue[0]["id"] <= mail_id

    def run(self):
        while True:
            self._wake.wait(1)
            self._wake.clear()
            try:
                while self.send_next():
                    pass
            except Exception:
                logging.exception("The mail queue could not be processed")

    def send_next(self):
        """Send the oldest queued mail. Returns False when there is none."""
        with self._store.transaction() as state:
            if not state["mail_queue"]:
                return False
            message = dict(state["mail_queue"][0])
        failure = None
        try:
            self._send(dict(message))
        except (Exception, SystemExit) as error:
            failure = hide_login_links(f"{type(error).__name__}: {error}")
            logging.warning("Mail %s could not be sent: %s", message["id"], failure)
        with self._store.transaction() as state:
            state["mail_queue"] = [m for m in state["mail_queue"] if m["id"] != message["id"]]
            if failure:
                state["mail_failures"].append(dict(
                    without_secrets(message),
                    at=clock.stamp(self._clock.now()), error=failure))
        with self._progress:
            self._progress.notify_all()
        return True
