"""Outgoing email: a queue saved with the club's state, delivered by a swappable sender.

An action (a sign-up, say) puts its emails in the queue as part of the same saved change,
so a mail outage never loses the action. Straight after the change is saved the queue is
delivered; a background thread retries failures for `mail_retry_hours`, after which the
email is marked `gave_up` and stays on the failure list (GET /mail/failures).

A queued email:
    {id, to, subject, body, kind, reply_to, trip_id, created_at,
     expires_at,              reminders and place offers are dropped once the trip starts
     attempts, last_error, next_try, gave_up}

Senders. MAIL_SENDER names an importable Python module with a function send(message),
where message is {"to", "subject", "body", "kind", "reply_to"}; it should raise an
exception if the email could not be sent. Left unset, each email is written as one JSON
file in DATA_DIR/outbox/.
"""

import importlib
import logging
import os
import threading
from datetime import timedelta

from .clock import format_time, parse_time
from .settings import ConfigError
from .store import write_json_atomic

log = logging.getLogger(__name__)

PUBLIC_FIELDS = ("to", "subject", "body", "kind", "reply_to")


class OutboxSender:
    """Writes each email to DATA_DIR/outbox/<id>-<kind>.json.

    The file name comes from the queue id, so if the server dies between writing a file
    and noting it as sent, the retry overwrites the same file rather than adding a copy.
    """

    def __init__(self, directory):
        self.directory = directory
        os.makedirs(directory, exist_ok=True)

    def send(self, message, message_id):
        path = os.path.join(self.directory, f"{message_id:08d}-{message['kind']}.json")
        write_json_atomic(path, message)


class ModuleSender:
    def __init__(self, module):
        self.module = module

    def send(self, message, message_id):
        self.module.send(dict(message))


def make_sender(module_name, data_dir):
    if not module_name:
        return OutboxSender(os.path.join(data_dir, "outbox"))
    try:
        module = importlib.import_module(module_name)
    except Exception as e:
        raise ConfigError(f"MAIL_SENDER module {module_name!r} could not be imported: {e}") from e
    if not callable(getattr(module, "send", None)):
        raise ConfigError(f"MAIL_SENDER module {module_name!r} has no send(message) function")
    return ModuleSender(module)


class Mailer:
    def __init__(self, store, templates, sender, clock, retry_hours):
        self.store = store
        self.templates = templates
        self.sender = sender
        self.clock = clock
        self.retry_hours = retry_hours
        self._delivering = threading.Lock()

    def queue(self, now, kind, to, values, reply_to, trip_id=None, expires_at=None):
        """Add an email to the queue. Call while holding the store lock; it is saved with the change."""
        subject, body = self.templates.render(kind, values)
        self.store.mail.append({
            "id": self.store.new_id("mail"),
            "to": to,
            "subject": subject,
            "body": body,
            "kind": kind,
            "reply_to": list(reply_to),
            "trip_id": trip_id,
            "created_at": format_time(now),
            "expires_at": expires_at,
            "attempts": 0,
            "last_error": None,
            "next_try": format_time(now),
            "gave_up": False,
        })

    def deliver_due(self):
        """Send every queued email that is due. Safe to call from any thread."""
        with self._delivering:
            due = self._take_due()
            if not due:
                return
            results = []
            for message in due:
                try:
                    self.sender.send({k: message[k] for k in PUBLIC_FIELDS}, message["id"])
                    results.append((message["id"], None))
                except Exception as e:  # any failure of the mail service counts
                    log.warning("could not send %s email %s to %s: %s",
                                message["kind"], message["id"], message["to"], e)
                    results.append((message["id"], f"{type(e).__name__}: {e}"))
            self._record(results)

    def _take_due(self):
        with self.store.lock:
            now = self.clock.now()
            due, stale = [], []
            for message in self.store.mail:
                if message["gave_up"]:
                    continue
                if message["expires_at"] and now >= parse_time(message["expires_at"]):
                    stale.append(message)
                elif parse_time(message["next_try"]) <= now:
                    due.append(dict(message))
            if stale:
                for message in stale:
                    self.store.mail.remove(message)
                self.store.save()
            return due

    def _record(self, results):
        with self.store.lock:
            now = self.clock.now()
            queued = {m["id"]: m for m in self.store.mail}
            for message_id, error in results:
                message = queued.get(message_id)
                if message is None:
                    continue
                if error is None:
                    self.store.mail.remove(message)
                    continue
                message["attempts"] += 1
                message["last_error"] = error
                give_up_at = parse_time(message["created_at"]) + timedelta(hours=self.retry_hours)
                if now >= give_up_at:
                    message["gave_up"] = True
                else:
                    wait = min(60 * 2 ** (message["attempts"] - 1), 3600)
                    message["next_try"] = format_time(now + timedelta(seconds=wait))
            self.store.save()

    def failures(self):
        """Emails that have failed at least once, oldest first, without bodies (login links)."""
        return [
            {k: m[k] for k in ("to", "subject", "kind", "created_at", "attempts",
                               "last_error", "gave_up")}
            for m in self.store.mail if m["attempts"] > 0
        ]
