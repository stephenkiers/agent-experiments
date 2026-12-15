"""Outgoing email: wording, queueing, and delivery with retries.

Mail is queued inside the change that causes it, so it is saved together with
that change. Then it is delivered: at once after the request, and by the
background worker otherwise, including retries. Each message is sent before it
leaves the queue, so a crash may send it twice but never loses it.

Where mail goes:
- By default, each message is written as one JSON file in DATA_DIR/outbox/.
- If MAIL_SENDER names a module, its send(message) function is called instead.
"""

import importlib
import json
import logging
import os
import threading
import uuid
from datetime import timedelta
from pathlib import Path

from .config import ConfigError
from .mail_defaults import KINDS
from .people import contact_members
from .timeutil import fmt_utc, parse_utc

log = logging.getLogger("club")

MAIL_FIELDS = ("id", "kind", "to", "subject", "body", "reply_to", "created_at")


def club_contact_list(settings):
    return [settings["club_contact"]] if settings["club_contact"] else []


def trip_reply_to(state, trip, settings):
    """Replies to a trip's mail go to its contacts, or to the club contact if none are left."""
    emails = [m["email"] for m in contact_members(state, trip)]
    return emails or club_contact_list(settings)


def queue(ctx, state, kind, to, values, reply_to):
    """Queue one email. `values` may hold any placeholder; only those the kind allows are used."""
    subject, body = render(ctx, kind, values)
    state["mail_queue"].append(
        {
            "id": uuid.uuid4().hex,
            "kind": kind,
            "to": to,
            "subject": subject,
            "body": body,
            "reply_to": list(reply_to),
            "created_at": fmt_utc(ctx.now),
        }
    )


def render(ctx, kind, values):
    """Return (subject, body) for this kind. A broken template falls back to the original wording."""
    fields, original = KINDS[kind]
    scope = {name: str(values.get(name, "")) for name in fields}
    path = ctx.templates_dir / f"{kind}.txt"
    try:
        if path.exists():
            return _fill(path.read_text(encoding="utf-8"), scope)
    except Exception as exc:  # any problem with a hand-edited template
        log.error("templates/%s.txt is broken (%s); sending the original wording instead.", kind, exc)
    return _fill(original, scope)


def _fill(text, scope):
    filled = text.replace("\r\n", "\n").format(**scope)
    head, _, rest = filled.partition("\n")
    if not head.startswith("Subject:"):
        raise ValueError("the first line must be 'Subject: ...'")
    subject = head[len("Subject:"):].strip()
    if not subject:
        raise ValueError("the subject is empty")
    return subject, rest.strip("\n") + "\n"


def write_missing_templates(templates_dir):
    """Create templates/<kind>.txt with the original wording for any that are missing."""
    templates_dir = Path(templates_dir)
    templates_dir.mkdir(parents=True, exist_ok=True)
    for kind, (_, original) in KINDS.items():
        path = templates_dir / f"{kind}.txt"
        if not path.exists():
            path.write_text(original, encoding="utf-8")


def failures_view(state):
    return [
        {
            "id": f["id"],
            "to": f["to"],
            "subject": f["subject"],
            "kind": f["kind"],
            "first_failed_at": f["first_failed_at"],
            "attempts": f["attempts"],
            "last_error": f["last_error"],
            "retrying": f["retrying"],
        }
        for f in state["mail_failures"]
    ]


def _backoff(attempts):
    """Wait a minute after the first failure, doubling each time, up to an hour."""
    return timedelta(seconds=min(60 * 2 ** (attempts - 1), 3600))


class Mailer:
    def __init__(self, data_dir, module_name=None, settings=None):
        self.settings = settings or (lambda: {"mail_retry_hours": 24})
        self.data_dir = Path(data_dir)
        self.module_name = module_name
        self._module = None
        self._delivery = threading.Lock()

    def check(self):
        """Import the mail module named by MAIL_SENDER, so a mistake stops the start."""
        if not self.module_name:
            return
        try:
            module = importlib.import_module(self.module_name)
        except ImportError as exc:
            raise ConfigError(
                f"MAIL_SENDER names '{self.module_name}', which can't be imported: {exc}"
            ) from exc
        if not callable(getattr(module, "send", None)):
            raise ConfigError(f"The MAIL_SENDER module '{self.module_name}' needs a send(message) function.")
        self._module = module

    def deliver(self, store, clock):
        """Send queued mail, and retry failed mail that is due."""
        with self._delivery:
            now = clock.now()
            with store.transaction() as state:
                pending = [dict(m) for m in state["mail_queue"]]
                due = [
                    dict(f)
                    for f in state["mail_failures"]
                    if f["retrying"] and parse_utc(f["next_attempt_at"]) <= now
                ]
            if not pending and not due:
                return
            outcomes = {m["id"]: self._attempt(m) for m in pending + due}
            with store.transaction() as state:
                _commit(state, now, pending, due, outcomes, timedelta(hours=self.settings()["mail_retry_hours"]))

    def _attempt(self, message):
        """Send one message. Returns None on success, or a description of the error."""
        mail = {key: message[key] for key in MAIL_FIELDS}
        try:
            if self._module is None:
                _write_outbox(self.data_dir, mail)
            else:
                self._module.send(dict(mail))
            return None
        except Exception as exc:
            log.error("Email %s (%s) could not be sent: %s", message["id"], message["kind"], exc)
            return f"{type(exc).__name__}: {exc}"


def _commit(state, now, pending, due, outcomes, retry_for):
    """Record the results of one delivery pass in the saved state."""
    pending_ids = {m["id"] for m in pending}
    state["mail_queue"] = [m for m in state["mail_queue"] if m["id"] not in pending_ids]
    for message in pending:
        error = outcomes[message["id"]]
        if error:
            state["mail_failures"].append(_new_failure(message, now, error))

    records = {f["id"]: f for f in state["mail_failures"]}
    sent = set()
    for message in due:
        record = records.get(message["id"])
        if record is None:
            continue
        error = outcomes[message["id"]]
        if error is None:
            sent.add(message["id"])
        else:
            record["attempts"] += 1
            record["last_error"] = error
            if now - parse_utc(record["first_failed_at"]) >= retry_for:
                record["retrying"] = False
            else:
                record["next_attempt_at"] = fmt_utc(now + _backoff(record["attempts"]))
    state["mail_failures"] = [f for f in state["mail_failures"] if f["id"] not in sent]


def _new_failure(message, now, error):
    return {
        **message,
        "first_failed_at": fmt_utc(now),
        "attempts": 1,
        "last_error": error,
        "retrying": True,
        "next_attempt_at": fmt_utc(now + _backoff(1)),
    }


def _write_outbox(data_dir, mail):
    outbox = Path(data_dir) / "outbox"
    outbox.mkdir(parents=True, exist_ok=True)
    stamp = mail["created_at"].replace("-", "").replace(":", "")
    name = f"{stamp}-{mail['id']}.json"
    tmp = outbox / f".{name}.tmp"  # written under a dot name, then renamed, so readers never see half a file
    tmp.write_text(json.dumps(mail, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, outbox / name)
