"""The mail queue: mail is saved with the change that caused it, then sent.

Feature code queues mail inside its transaction::

    app.mailer.queue(state, "signup", to=member["email"], now=now,
                     values={"name": ..., "title": ..., "starts_at": trip_start},
                     reply_to=["leader@example.org"])

Datetime values are written in club time, 24-hour (e.g. "Saturday 1 May 2027
at 09:00"). Because the mail is saved in the same transaction as the change, a
crash can never lose it, and a change never fails just because mail is down
(client answer Q50).

``flush()`` sends whatever is due. The HTTP layer calls it after each request
(so mail goes before the reply) and the job runner calls it on every pass
(retries). A message that fails is retried with growing gaps (1, 2, 4 ...
minutes, at most an hour apart) until ``mail_retry_hours`` after it was first
queued; then it is marked ``gave_up`` and stays on the failure list that
organisers read at ``GET /mail/failures``. Sent messages leave the queue.

Delivery is at least once: if the server dies between handing a message to the
sender and recording that, the message is sent again on restart.

**Trip-bound mail.** Some mail is only any use before a trip starts (reminders
and place offers, plan item 34). It is queued with ``trip_id`` and
``expires_at`` (the start). Mail still unsent at that time is not sent: if it
was never tried it is dropped; if it had already failed, it is given up early
and stays on the failure list, just as when ``mail_retry_hours`` runs out.
``withdraw`` does the same at once (a cancelled trip), and ``set_expiry``
follows a trip whose start time moved.

**Imported failures.** Failures carried over from another server by
``IMPORT_FILE`` keep every detail but carry ``imported: true`` and are never
retried, so moving house sends no old mail again (plan item 52).
"""

import copy
import logging
import threading
from datetime import datetime, timedelta

from .. import clock
from ..store import next_id

log = logging.getLogger(__name__)

MAX_RETRY_GAP_MINUTES = 60


class Mailer:
    def __init__(self, store, clock_, club_time, templates, sender, retry_hours):
        self._store = store
        self._clock = clock_
        self._club_time = club_time
        self._templates = templates
        self._send = sender
        self._retry_hours = retry_hours
        self._dispatch_lock = threading.Lock()

    # -- queueing (inside a transaction) -----------------------------------

    def compose(self, kind, to, values=None, reply_to=None):
        """Build the message dict that is handed to the sender."""
        shown = {k: self._show(v) for k, v in (values or {}).items()}
        subject, body = self._templates.render(kind, shown)
        message = {"to": to, "subject": subject, "body": body, "kind": kind}
        if reply_to is not None:
            message["reply_to"] = list(reply_to)
        return message

    def queue(self, state, kind, to, now, values=None, reply_to=None, trip_id=None, expires_at=None):
        """Save a message to be sent. ``expires_at`` (a datetime) is when it stops being worth sending."""
        message = self.compose(kind, to, values, reply_to)
        stamp = clock.to_iso(now)
        entry = {
            "id": next_id(state, "mail"),
            "message": message,
            "created_at": stamp,
            "attempts": 0,
            "last_error": None,
            "next_attempt_at": stamp,
            "gave_up": False,
        }
        if trip_id is not None:
            entry["trip_id"] = trip_id
        if expires_at is not None:
            entry["expires_at"] = clock.to_iso(expires_at)
        state["mail"].append(entry)
        return entry

    def withdraw(self, state, trip_id, kinds, reason, unless_expires_at=None):
        """Stop unsent mail of ``kinds`` about a trip (e.g. reminders for a cancelled trip).

        Mail expiring exactly at ``unless_expires_at`` (a datetime) is kept.
        """
        keep = clock.to_iso(unless_expires_at) if unless_expires_at is not None else None
        for entry in list(state["mail"]):
            if entry.get("trip_id") != trip_id or entry["message"]["kind"] not in kinds:
                continue
            if keep is not None and entry.get("expires_at") == keep:
                continue
            self._stop(state, entry, reason)

    @staticmethod
    def set_expiry(state, trip_id, kinds, expires_at):
        """A trip's start moved: its expiring mail of ``kinds`` now lasts until the new start."""
        for entry in state["mail"]:
            if entry.get("trip_id") == trip_id and entry["message"]["kind"] in kinds and "expires_at" in entry:
                entry["expires_at"] = clock.to_iso(expires_at)

    def _stop(self, state, entry, reason):
        """Never send ``entry``: drop it if untried, else give it up and keep it listed."""
        if entry["gave_up"] or entry.get("imported"):
            return
        message = entry["message"]
        if entry["attempts"] == 0:
            state["mail"].remove(entry)
            log.info("not sending %s mail to %s: %s", message["kind"], message["to"], reason)
        else:
            entry["gave_up"] = True
            log.error("gave up sending %s mail to %s: %s", message["kind"], message["to"], reason)

    def _expire(self, now):
        stamp = clock.to_iso(now)
        with self._store.read() as state:
            if not any(self._expired(e, stamp) for e in state["mail"]):
                return
        with self._store.transaction() as state:
            for entry in [e for e in state["mail"] if self._expired(e, stamp)]:
                self._stop(state, entry, "the trip has started")

    @staticmethod
    def _expired(entry, stamp):
        return (
            not entry["gave_up"] and not entry.get("imported")
            and entry.get("expires_at") is not None and entry["expires_at"] <= stamp
        )

    def _show(self, value):
        if isinstance(value, datetime):
            return self._club_time.date_and_time(value)
        if value is None:
            return ""
        return str(value)

    # -- sending ---------------------------------------------------------

    def flush(self):
        """Send every message that is due now. Safe to call from any thread."""
        with self._dispatch_lock:
            now = self._clock.now()
            stamp = clock.to_iso(now)
            self._expire(now)
            with self._store.read() as state:
                due = [
                    copy.deepcopy(e)
                    for e in state["mail"]
                    # A first attempt is always due, even if the test clock
                    # has been moved back since the mail was queued.
                    if not e["gave_up"] and not e.get("imported")
                    and (e["attempts"] == 0 or e["next_attempt_at"] <= stamp)
                ]
            for entry in due:
                self._deliver(entry)

    def _deliver(self, entry):
        try:
            self._send(copy.deepcopy(entry["message"]))
            error = None
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"[:500]
            log.warning("sending %s mail to %s failed: %s", entry["message"]["kind"], entry["message"]["to"], error)
        with self._store.transaction() as state:
            index = next((i for i, e in enumerate(state["mail"]) if e["id"] == entry["id"]), None)
            if index is None:
                return
            if error is None:
                del state["mail"][index]
                return
            self._record_failure(state["mail"][index], error, self._clock.now())

    def _record_failure(self, entry, error, now):
        entry["attempts"] += 1
        entry["last_error"] = error
        deadline = clock.parse_utc(entry["created_at"]) + timedelta(hours=self._retry_hours)
        if entry.get("expires_at"):
            deadline = min(deadline, clock.parse_utc(entry["expires_at"]))
        if now >= deadline:
            entry["gave_up"] = True
            log.error("gave up sending %s mail to %s: %s", entry["message"]["kind"], entry["message"]["to"], error)
            return
        gap = timedelta(minutes=min(2 ** (entry["attempts"] - 1), MAX_RETRY_GAP_MINUTES))
        entry["next_attempt_at"] = clock.to_iso(min(now + gap, deadline))

    # -- reporting -------------------------------------------------------

    @staticmethod
    def failure_entries(state):
        """Queued mail that has failed at least once (retrying or given up)."""
        return [e for e in state["mail"] if e["attempts"] > 0]

    @staticmethod
    def describe_failure(entry):
        """The public view of a failure. The body is left out so login links stay private."""
        message = entry["message"]
        return {
            "to": message["to"],
            "subject": message["subject"],
            "kind": message["kind"],
            "created_at": entry["created_at"],
            "attempts": entry["attempts"],
            "last_error": entry["last_error"],
            "gave_up": entry["gave_up"],
        }
