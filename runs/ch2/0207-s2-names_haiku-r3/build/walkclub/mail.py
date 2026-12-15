"""Sending mail: the MAIL_SENDER module, the record of failures, and the retries."""

import importlib
import logging
import os
import uuid

from .errors import StartupError
from .store import write_json_file
from .timeutil import format_time, parse_time

log = logging.getLogger("walkclub.mail")

OUTBOX_SENDER = "outbox"


def load_sender(setting, data_dir, clock):
    """Return the send(message) function named by MAIL_SENDER.

    Unset (or "outbox") writes each mail as a file in DATA_DIR/outbox/. Anything else
    must name an importable module with a send(message) function.
    """
    if not setting or setting == OUTBOX_SENDER:
        return make_outbox_sender(data_dir, clock)
    try:
        module = importlib.import_module(setting)
    except Exception as error:
        raise StartupError(f"MAIL_SENDER names {setting!r}, which cannot be imported ({error}).")
    send = getattr(module, "send", None)
    if not callable(send):
        raise StartupError(f"MAIL_SENDER module {setting!r} has no send(message) function.")
    return send


def make_outbox_sender(data_dir, clock):
    folder = os.path.join(data_dir, "outbox")

    def send(message):
        os.makedirs(folder, exist_ok=True)
        record = {
            "to": message["to"],
            "subject": message["subject"],
            "body": message["body"],
            "kind": message["kind"],
            "reply_to": message.get("reply_to", []),
        }
        name = f"{clock.now():%Y%m%dT%H%M%S}-{uuid.uuid4().hex}.json"
        tmp = os.path.join(data_dir, name + ".tmp")
        write_json_file(tmp, record)
        os.replace(tmp, os.path.join(folder, name))

    return send


def _describe(error):
    return f"{type(error).__name__}: {error}"


class Mailer:
    """Sends mail. A mail that fails is kept and retried, and listed for organisers.

    The first attempt happens straight away. Failed mail is retried every
    `retry_every` until `give_up_after` has passed since it first failed; after that it
    stays in the failures list marked not retrying.
    """

    def __init__(self, sender, store, retry_every, give_up_after):
        self._sender = sender
        self._store = store
        self._retry_every = retry_every
        self._give_up_after = give_up_after

    @property
    def _failures(self):
        return self._store.data["mail_failures"]

    def deliver(self, message, now):
        try:
            self._sender(dict(message))
        except Exception as error:  # a mail failure is recorded, never raised to the caller
            failure_id = self._store.next_id("failure")
            when = format_time(now)
            self._failures[str(failure_id)] = {
                "id": failure_id,
                "to": message["to"],
                "subject": message["subject"],
                "kind": message["kind"],
                "first_failed_at": when,
                "last_tried_at": when,
                "attempts": 1,
                "error": _describe(error),
                "retrying": True,
                "message": dict(message),
            }
            log.warning("Mail (%s) to %s failed; it will be retried: %s", message["kind"], message["to"], _describe(error))

    def retry_due(self, now):
        """Retry failed mail that is due. Returns True if anything changed."""
        changed = False
        for key, record in list(self._failures.items()):
            if not record["retrying"]:
                continue
            if now < parse_time(record["last_tried_at"]) + self._retry_every:
                continue
            changed = True
            try:
                self._sender(dict(record["message"]))
            except Exception as error:
                record["attempts"] += 1
                record["last_tried_at"] = format_time(now)
                record["error"] = _describe(error)
                if now >= parse_time(record["first_failed_at"]) + self._give_up_after:
                    record["retrying"] = False
                    log.error("Giving up on mail %s to %s after %d attempts; it is on the failures list.",
                              key, record["to"], record["attempts"])
            else:
                del self._failures[key]
                log.info("Mail %s to %s delivered on retry.", key, record["to"])
        return changed

    def failures(self):
        return [
            {
                "id": record["id"],
                "to": record["to"],
                "subject": record["subject"],
                "kind": record["kind"],
                "first_failed_at": record["first_failed_at"],
                "last_tried_at": record["last_tried_at"],
                "attempts": record["attempts"],
                "error": record["error"],
                "retrying": record["retrying"],
            }
            for record in sorted(self._failures.values(), key=lambda r: r["id"])
        ]
