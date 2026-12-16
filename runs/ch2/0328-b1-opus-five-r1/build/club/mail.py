"""Outgoing email.

Sending is in two steps so that an action never depends on the mail service:

1. ``mailer.queue(state, kind, to, values, ...)`` is called inside the
   action's transaction.  It fills in the wording from the templates and
   stores the email in ``state["mail"]``.  The email is therefore saved
   together with the change it reports, or not at all.
2. ``mailer.flush()`` delivers everything due.  The HTTP layer calls it after
   each request has committed (so mail has gone before the reply), and the
   background runner calls it on every tick to retry failures.

A delivered email is removed from the store.  One that fails is retried, with
growing gaps, for ``mail_retry_hours`` after it was first queued; then it is
marked ``gave_up`` and stays in the store, where organisers see it through
``GET /mail/failures``.  An email given an ``expires_at`` (a reminder, say,
which is pointless once the trip has started) is dropped if it has still not
gone by then; if it has already failed, retries stop at that moment and it is
marked ``gave_up``.

If the server dies between sending and recording the delivery, the email is
sent again on restart.  The outbox names files by mail id, so for the outbox
that just rewrites the same file.

Mail about a trip can carry its ``trip_id``, so that ``withdraw()`` can stop
it if it no longer makes sense (a reminder for a trip that was cancelled or
moved).  Failed mail brought in from another server by ``IMPORT_FILE`` is
marked ``imported``: it is kept for organisers to see but never retried, so
an import sends nothing.

Where mail goes is chosen by ``MAIL_SENDER``: unset (or ``outbox``) writes
each email as a JSON file in ``DATA_DIR/outbox/``; otherwise it names an
importable Python module with a ``send(message)`` function, where ``message``
is the dict that would have gone to the outbox.  ``send`` raising any
exception counts as a failure.
"""

import importlib
import json
import logging
import os
import threading
from datetime import timedelta

from .clock import format_utc, parse_utc
from .settings import SettingsError
from .store import next_id, write_file_atomically

log = logging.getLogger(__name__)

FIRST_RETRY_MINUTES = 5
LONGEST_RETRY_MINUTES = 60


class OutboxSender:
    """Writes each email as ``DATA_DIR/outbox/<mail id>-<kind>.json``."""

    def __init__(self, data_dir):
        self.folder = os.path.join(data_dir, "outbox")
        self._scratch = os.path.join(data_dir, ".scratch")
        os.makedirs(self.folder, exist_ok=True)

    def send(self, message, mail_id):
        name = f"{mail_id:06d}-{message['kind']}.json"
        write_file_atomically(os.path.join(self.folder, name),
                              json.dumps(message, indent=2, ensure_ascii=False) + "\n",
                              self._scratch)


class ModuleSender:
    """Hands each email to ``<module>.send(message)``."""

    def __init__(self, module):
        self.module = module

    def send(self, message, mail_id):
        self.module.send(dict(message))


def make_sender(module_name, data_dir):
    """The sender chosen by MAIL_SENDER.  Raises SettingsError if it cannot be used."""
    if module_name is None:
        return OutboxSender(data_dir)
    try:
        module = importlib.import_module(module_name)
    except Exception as error:  # any import failure means the setting is unusable
        raise SettingsError([f"MAIL_SENDER: cannot import module {module_name!r} ({error})"])
    if not callable(getattr(module, "send", None)):
        raise SettingsError([f"MAIL_SENDER: module {module_name!r} has no send(message) function"])
    return ModuleSender(module)


def _retry_gap(attempts):
    return timedelta(minutes=min(FIRST_RETRY_MINUTES * 2 ** (attempts - 1), LONGEST_RETRY_MINUTES))


class Mailer:
    def __init__(self, store, clock, templates, sender, config, organiser_email):
        self.store = store
        self.clock = clock
        self.templates = templates
        self.sender = sender
        self.config = config
        self.organiser_email = organiser_email
        self._sending = threading.Lock()

    def club_contact(self, state):
        """Where replies go when nobody more specific is set.

        ``club_contact`` from the config; else the first (longest-standing)
        current organiser; else ORGANISER_EMAIL, as a last resort.
        """
        if self.config.club_contact:
            return self.config.club_contact
        organisers = [m for m in state["members"].values()
                      if m.get("organiser") and m.get("active") and m.get("email")]
        if organisers:
            return min(organisers, key=lambda m: m["id"])["email"]
        return self.organiser_email

    def queue(self, state, kind, to, values, reply_to=None, expires_at=None, trip_id=None):
        """Store an email for delivery, inside the caller's transaction.

        ``values`` fills the template placeholders.  ``reply_to`` is a list of
        addresses; left out (or empty), replies go to the club contact.
        ``expires_at`` is an aware datetime after which the email is not sent.
        ``trip_id`` names the trip the email is about, for ``withdraw()``.
        Returns the mail id.
        """
        subject, body = self.templates.render(kind, values)
        if not reply_to:
            contact = self.club_contact(state)
            reply_to = [contact] if contact else []
        mail_id = next_id(state, "mail")
        now = format_utc(self.clock.now())
        state["mail"][str(mail_id)] = {
            "id": mail_id,
            "message": {"to": to, "subject": subject, "body": body, "kind": kind,
                        "reply_to": list(reply_to)},
            "created_at": now,
            "next_attempt_at": now,
            "expires_at": format_utc(expires_at) if expires_at else None,
            "attempts": 0,
            "last_error": None,
            "gave_up": False,
            "trip_id": trip_id,
        }
        return mail_id

    @staticmethod
    def withdraw(state, should_stop, reason):
        """Stop undelivered mail for which ``should_stop(entry)`` is true.

        Mail never tried is simply dropped.  Mail that has already failed is
        marked ``gave_up`` (with ``reason``), so it stays on the failure list.
        """
        for key, entry in list(state["mail"].items()):
            if entry["gave_up"] or not should_stop(entry):
                continue
            if entry["attempts"]:
                entry["gave_up"] = True
                entry["last_error"] = f"{entry['last_error']} ({reason}, not retried)"
            else:
                del state["mail"][key]

    def flush(self):
        """Deliver every email that is due.  Safe to call from any thread."""
        with self._sending:
            now = self.clock.now()
            with self.store.read() as state:
                due = [json.loads(json.dumps(entry)) for entry in state["mail"].values()
                       if not entry["gave_up"] and not entry.get("imported")
                       and parse_utc(entry["next_attempt_at"]) <= now]
            for entry in sorted(due, key=lambda e: e["id"]):
                self._deliver(entry, now)

    def _deliver(self, entry, now):
        key = str(entry["id"])
        message = entry["message"]
        if entry["expires_at"] and now >= parse_utc(entry["expires_at"]):
            with self.store.transaction() as state:
                if entry["attempts"]:
                    stored = state["mail"][key]
                    stored["gave_up"] = True
                    stored["last_error"] = f"{stored['last_error']} (no longer relevant, not retried)"
                else:
                    del state["mail"][key]
            log.info("Mail %s (%s to %s) not sent: no longer relevant.", key, message["kind"], message["to"])
            return
        try:
            self.sender.send(message, entry["id"])
        except Exception as error:  # any sender failure is recorded, never fatal
            self._record_failure(key, entry, now, error)
            return
        with self.store.transaction() as state:
            state["mail"].pop(key, None)

    def _record_failure(self, key, entry, now, error):
        deadline = parse_utc(entry["created_at"]) + timedelta(hours=self.config.mail_retry_hours)
        if entry["expires_at"]:
            # Look again at the expiry itself, so the email is given up right then.
            deadline = min(deadline, parse_utc(entry["expires_at"]))
        with self.store.transaction() as state:
            stored = state["mail"][key]
            stored["attempts"] += 1
            stored["last_error"] = (str(error) or type(error).__name__)[:500]
            stored["last_attempt_at"] = format_utc(now)
            if now >= deadline:
                stored["gave_up"] = True
            else:
                stored["next_attempt_at"] = format_utc(min(now + _retry_gap(stored["attempts"]), deadline))
            gave_up = stored["gave_up"]
        message = entry["message"]
        if gave_up:
            log.error("Mail %s (%s to %s) failed and will not be retried: %s",
                      key, message["kind"], message["to"], error)
        else:
            log.warning("Mail %s (%s to %s) failed, will retry: %s",
                        key, message["kind"], message["to"], error)

    @staticmethod
    def failures(state):
        """Emails that have failed at least once, oldest first, without bodies."""
        entries = sorted((e for e in state["mail"].values() if e["attempts"] > 0),
                         key=lambda e: e["id"])
        return [{
            "to": e["message"]["to"],
            "subject": e["message"]["subject"],
            "kind": e["message"]["kind"],
            "created_at": e["created_at"],
            "attempts": e["attempts"],
            "last_error": e["last_error"],
            "gave_up": e["gave_up"],
        } for e in entries]
