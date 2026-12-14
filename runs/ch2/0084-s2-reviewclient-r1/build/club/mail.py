"""Outgoing email.

Mail is first queued in the database, in the same transaction as the change it reports,
and then delivered. So a change is never lost because the mail service is down, and mail
is never sent for a change that did not happen.

To use a real mail service, write a class with a `send(message: MailMessage)` method and
set MAIL_SENDER to "some.module:ClassName". The class is constructed with the data
directory. `send` must raise errors.MailSendError, with a category, if the message was
not sent. Anything else it raises is treated as a fault: the mail is kept and retried,
and the fault shows up in the server log and at /health.
"""

from __future__ import annotations

import datetime as dt
import importlib
import json
import logging
import os
import re
import string
import time
import uuid
from typing import Protocol, cast

from . import limits, times
from .app import App, Unit
from .errors import MailErrorCategory, MailSendError, StartupError
from .models import MailKind, MailMessage, MailState, QueuedMail

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates")


class Sender(Protocol):
    def send(self, message: MailMessage) -> None:
        """Send one email. Raises MailSendError if it has not been sent."""


class OutboxSender:
    """Writes each email as a JSON file in DATA_DIR/outbox/."""

    def __init__(self, data_dir: str) -> None:
        self.data_dir = data_dir
        self.folder = os.path.join(data_dir, "outbox")

    def send(self, message: MailMessage) -> None:
        """Readers never see half a file. Raises MailSendError(STORAGE) if it cannot write."""
        partial = os.path.join(self.data_dir, message.id + ".partial")
        try:
            os.makedirs(self.folder, exist_ok=True)
            with open(partial, "w", encoding="utf-8") as f:
                json.dump(vars(message), f, ensure_ascii=False, indent=2)
            os.replace(partial, os.path.join(self.folder, message.id + ".json"))
        except OSError:
            raise MailSendError(MailErrorCategory.STORAGE) from None
        finally:
            if os.path.exists(partial):
                os.remove(partial)


def make_sender(name: str, data_dir: str) -> Sender:
    """The sender MAIL_SENDER names. Raises StartupError if it cannot be loaded."""
    if name in ("", "outbox"):
        return OutboxSender(data_dir)
    module, _, class_name = name.partition(":")
    try:
        factory = getattr(importlib.import_module(module), class_name)
    except (ImportError, AttributeError):
        raise StartupError(f"MAIL_SENDER: cannot load {name}") from None
    return cast(Sender, factory(data_dir))


def queue(unit: Unit, recipient: str, kind: MailKind, context: dict[str, str],
          reply_to: list[str], expires_at: str | None = None) -> None:
    """Queue one email, worded by templates/<kind>.txt when it is sent.

    `context` fills the template. Nothing is sent after `expires_at`. The mail goes only
    if the surrounding unit commits. Raises sqlite3.Error if it cannot be stored.
    """
    # Starts with the time, so that outbox files sort in the order they were queued.
    mail_id = f"{time.time_ns()}-{uuid.uuid4().hex[:limits.MAIL_ID_RANDOM_CHARS]}"
    unit.store.insert_mail(
        mail_id, recipient, kind, context, reply_to, unit.now_iso(), expires_at, unit.request_id)


def render(kind: MailKind, context: dict[str, str]) -> tuple[str, str]:
    """Return (subject, body). The first line of a template is 'Subject: ...'.

    Placeholders with no value are left as written. A login email needs context["link"].
    Raises MailSendError(TEMPLATE) if the file is missing, not UTF-8 or has no subject.
    """
    try:
        with open(os.path.join(TEMPLATE_DIR, kind.value + ".txt"), encoding="utf-8-sig") as f:
            first, _, rest = f.read().partition("\n")
    except (OSError, UnicodeDecodeError):
        raise MailSendError(MailErrorCategory.TEMPLATE) from None
    if not first.startswith("Subject:"):
        raise MailSendError(MailErrorCategory.TEMPLATE)

    def fill(part: str) -> str:
        return string.Template(part).safe_substitute(context)

    subject = " ".join(fill(first[len("Subject:"):]).split())
    body = re.sub(r"\n{3,}", "\n\n", fill(rest)).strip() + "\n"
    # A reworded login email must not lose the link, or nobody can get in.
    if kind is MailKind.LOGIN and context["link"] not in body:
        body += "\n" + context["link"] + "\n"
    return subject, body


def deliver_due(app: App, sender: Sender) -> bool:
    """Send up to one batch of due mail. True if there may be more waiting.

    Only one thread may call this. MailSendError is recorded and retried later. Any other
    exception from the sender is re-raised, after the mail has been put back for retry.
    Also raises ConfigError, ClockError or sqlite3.Error.
    """
    with app.unit() as unit:
        now, retry_hours = unit.now, unit.settings.mail_retry_hours
        unit.store.purge_mail(MailState.SENT, unit.iso_from_now(days=-limits.SENT_MAIL_DAYS))
        unit.store.purge_mail(MailState.FAILED,
                              unit.iso_from_now(days=-limits.FAILED_MAIL_DAYS))
        due = unit.store.due_mail(unit.now_iso(), limits.MAIL_BATCH)
    for queued in due:
        _deliver(app, sender, queued, now, retry_hours)
    return len(due) == limits.MAIL_BATCH


def _deliver(app: App, sender: Sender, queued: QueuedMail, now: dt.datetime,
             retry_hours: int) -> None:
    if queued.expires_at and queued.expires_at <= times.iso(now):
        with app.transaction() as store:
            store.record_attempt(
                queued.id, MailState.FAILED, queued.subject,
                queued.error or MailErrorCategory.EXPIRED.value, queued.attempts,
                times.iso(now))
        return

    subject = queued.subject
    error: MailErrorCategory | None = MailErrorCategory.UNEXPECTED
    try:
        subject, body = render(queued.kind, queued.context)
        # Outside the lock: a slow mail service must not hold up sign-ups.
        sender.send(MailMessage(queued.id, queued.recipient, subject, body,
                                queued.kind.value, queued.reply_to))
        error = None
    except MailSendError as failure:
        error = failure.category
    finally:
        if error:
            logging.error("request=%s could not send %s mail %s: %s", queued.request_id,
                          queued.kind.value, queued.id, error.value)
        _record(app, queued, subject, error, now, retry_hours)


def _record(app: App, queued: QueuedMail, subject: str, error: MailErrorCategory | None,
            now: dt.datetime, retry_hours: int) -> None:
    """Note how an attempt went, and when to try again if it is worth it."""
    attempts = queued.attempts + 1
    state, next_attempt = MailState.SENT, now
    if error:
        wait = limits.MAIL_RETRY_MINUTES[min(attempts, len(limits.MAIL_RETRY_MINUTES)) - 1]
        next_attempt = now + dt.timedelta(minutes=wait)
        give_up = times.parse(queued.created_at) + dt.timedelta(hours=retry_hours)
        state = MailState.FAILED if next_attempt > give_up else MailState.PENDING
    with app.transaction() as store:
        store.record_attempt(queued.id, state, subject, error.value if error else "",
                             attempts, times.iso(next_attempt))


def failures(unit: Unit, limit: int, offset: int) -> list[dict[str, object]]:
    """Mail that has not got through, newest first. Bodies are left out: they can hold
    login links. Raises sqlite3.Error."""
    return [{
        "to": mail.recipient, "kind": mail.kind.value, "subject": mail.subject,
        "error": mail.error, "attempts": mail.attempts, "created_at": mail.created_at,
        "created_at_local": times.local_short(times.parse(mail.created_at), unit.settings.zone),
        "retrying": mail.state is MailState.PENDING, "request_id": mail.request_id,
    } for mail in unit.store.troubled_mail(limit, offset)]
