"""Delivering queued mail.

To move to a real mail service, write a class that matches Sender, add it to
SENDERS (or name it as "package.module:ClassName") and set the MAIL_SENDER
environment variable. Nothing else changes.
"""
from __future__ import annotations

import datetime as dt
import importlib
import json
import logging
import os
import re
import sqlite3
import threading
import traceback
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Protocol

from . import auth, clock, notices, templates
from .context import Context
from .errors import ClockError, ConfigError, Conflict, MailError, NotFound
from .limits import GIVE_UP_AFTER, MAX_ERROR_LENGTH, RETRY_MINUTES
from .models import MailKind, Page, QueuedMail

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Message:
    # The same on every attempt at one email, so a repeat after a crash can be
    # recognised.
    id: str
    to: str
    reply_to: list[str]
    subject: str
    body: str
    kind: str


class Sender(Protocol):
    # True if sending is quick enough to do before replying to a request.
    immediate: bool

    def send(self, message: Message) -> None:
        """Send one email. Raise MailError or OSError if it cannot be sent."""


class OutboxSender:
    """Writes each email as a JSON file in DATA_DIR/outbox/."""

    immediate = True

    def __init__(self, data_dir: str) -> None:
        self._folder = os.path.join(data_dir, "outbox")

    def send(self, message: Message) -> None:
        os.makedirs(self._folder, exist_ok=True)
        path = os.path.join(self._folder, message.id + ".json")
        content = {"to": message.to, "subject": message.subject, "body": message.body,
                   "kind": message.kind, "reply_to": message.reply_to}
        with open(path + ".tmp", "w", encoding="utf-8") as handle:
            json.dump(content, handle, ensure_ascii=False, indent=2)
        os.replace(path + ".tmp", path)


SENDERS: dict[str, Callable[[str], Sender]] = {"outbox": OutboxSender}


def make_sender(name: str, data_dir: str) -> Sender:
    """Raises ValueError, ImportError or AttributeError for a bad name."""
    factory = SENDERS.get(name)
    if factory is None:
        module, _, class_name = name.partition(":")
        if not class_name:
            raise ValueError(f"unknown MAIL_SENDER {name!r}")
        factory = getattr(importlib.import_module(module), class_name)
    sender: Sender = factory(data_dir)
    if not callable(getattr(sender, "send", None)) or not isinstance(
            getattr(sender, "immediate", None), bool):
        raise ValueError(f"MAIL_SENDER {name!r} needs 'send' and 'immediate'")
    return sender


def describe(error: Exception) -> str:
    """An error safe to store and show: no paths, addresses or login links."""
    if isinstance(error, OSError):
        text = f"{type(error).__name__}: {error.strerror or 'mail could not be sent'}"
    elif isinstance(error, MailError):
        text = str(error)
    else:
        text = f"unexpected {type(error).__name__}"
    text = re.sub(r"token=[^\s&'\"]+", "token=[removed]", text)
    text = re.sub(r"[^\s'\"<>]+@[^\s'\"<>]+", "[address]", text)
    return text[:MAX_ERROR_LENGTH]


class Postman:
    """Sends what is waiting in the mail table, retrying failures."""

    def __init__(self, transaction: Callable[[], AbstractContextManager[Context]],
                 sender: Sender) -> None:
        self._transaction = transaction
        self.sender = sender
        self._lock = threading.Lock()  # stops two threads sending the same mail

    def deliver_due(self) -> None:
        """Send everything that is due, and tell organisers about anything
        newly given up on.

        A failure to send is recorded against the email, not raised. Raises
        sqlite3.Error, or ClockError if the time cannot be read.
        """
        with self._lock:
            lost = self._expire()
            lost += self._send_due()
            if self._raise_alerts(lost):
                self._send_due()

    def _expire(self) -> list[QueuedMail]:
        with self._transaction() as ctx:
            expired = ctx.store.expired_mail(ctx.now)
            for mail in expired:
                ctx.store.mark_failed(mail.id, mail.recipient, mail.attempts,
                                      mail.last_error or "too late to send", ctx.now, True)
        return expired

    def _send_due(self) -> list[QueuedMail]:
        with self._transaction() as ctx:
            due = ctx.store.due_mail_ids(ctx.now)
        return [mail for mail in map(self._deliver, due) if mail]

    def _raise_alerts(self, lost: list[QueuedMail]) -> bool:
        kinds = sorted(mail.kind.value for mail in lost if mail.kind != MailKind.ALERT)
        if not kinds:
            return False
        with self._transaction() as ctx:
            notices.alert_organisers(
                ctx, f"{len(kinds)} email(s) could not be sent and will not be retried "
                f"({', '.join(sorted(set(kinds)))}). See the list of mail failures, where "
                "they can be retried or dismissed.")
        return True

    def _prepare(self, ctx: Context, mail: QueuedMail) -> Message:
        """Word an email, to the member's address as it is now."""
        to, values = mail.recipient, dict(mail.values)
        if mail.member_id is not None:
            member = ctx.store.member(mail.member_id)
            if member:
                to = member.email
        if mail.kind == MailKind.LOGIN:
            assert mail.member_id is not None and mail.expires_at is not None
            values["link"] = auth.new_link(ctx, mail.member_id, mail.expires_at)
        subject, body = templates.render(mail.kind, values)
        trip = ctx.store.trip(mail.trip_id) if mail.trip_id is not None else None
        return Message(f"{mail.id:08d}-{mail.uid}", to, notices.reply_to(ctx, trip),
                       subject, body, mail.kind.value)

    def _deliver(self, mail_id: int) -> QueuedMail | None:
        """Try one email. Returns it if we have now given up on it."""
        recipient = ""
        try:
            with self._transaction() as ctx:
                mail = ctx.store.mail(mail_id)
                if mail is None:  # withdrawn since we looked
                    return None
                recipient = mail.recipient
                message = self._prepare(ctx, mail)
                recipient = message.to
            # The database is not locked while sending, which may be slow.
            self.sender.send(message)
        except (MailError, OSError) as error:
            log.warning("could not send mail id=%s: %s", mail_id, describe(error))
            return self._failed(mail_id, recipient, error)
        except (sqlite3.Error, ClockError, ConfigError):
            raise  # our own trouble, not the sender's
        except Exception as error:  # noqa: BLE001 - recorded, see below
            # A fault in a sender must not stop other mail or fail a sign-up.
            # It is recorded where organisers can see it.
            log.error("fault sending mail id=%s: %s\n%s", mail_id, type(error).__name__,
                      "".join(traceback.format_tb(error.__traceback__)))
            return self._failed(mail_id, recipient, error)
        with self._transaction() as ctx:
            ctx.store.mark_sent(mail_id, recipient, ctx.now)
        log.info("sent mail id=%s kind=%s member=%s trip=%s",
                 mail_id, mail.kind.value, mail.member_id, mail.trip_id)
        return None

    def _failed(self, mail_id: int, recipient: str, error: Exception) -> QueuedMail | None:
        with self._transaction() as ctx:
            mail = ctx.store.mail(mail_id)
            if mail is None:
                return None
            attempts = mail.attempts + 1
            wait = RETRY_MINUTES[min(attempts, len(RETRY_MINUTES)) - 1]
            abandoned = ctx.now - mail.retry_since >= GIVE_UP_AFTER
            ctx.store.mark_failed(mail_id, recipient or mail.recipient, attempts,
                                  describe(error), ctx.now + dt.timedelta(minutes=wait),
                                  abandoned)
            log.warning("mail id=%s kind=%s member=%s trip=%s attempt=%s gave_up=%s",
                        mail_id, mail.kind.value, mail.member_id, mail.trip_id, attempts,
                        abandoned)
            return mail if abandoned else None


def failures(ctx: Context, page: Page) -> dict[str, object]:
    """Mail that has failed and not since been sent or dismissed. Bodies are
    left out: they are not needed to sort the problem out."""
    return {
        "failures": [{
            "id": m.id, "to": m.recipient, "kind": m.kind.value, "member_id": m.member_id,
            "trip_id": m.trip_id, "created_at": clock.iso(m.created_at),
            "attempts": m.attempts, "error": m.last_error, "gave_up": m.abandoned,
        } for m in ctx.store.failures(page)],
        "total": ctx.store.failure_count(), "limit": page.limit, "offset": page.offset,
    }


def _failure(ctx: Context, mail_id: int) -> QueuedMail:
    mail = ctx.store.mail(mail_id)
    if mail is None or mail.last_error is None:
        raise NotFound("There is no such failed email.")
    return mail


def retry(ctx: Context, mail_id: int) -> None:
    """Try a failed email again now.

    Raises NotFound, or Conflict if it is too late for it to be any use.
    """
    mail = _failure(ctx, mail_id)
    if mail.expires_at is not None and mail.expires_at <= ctx.now:
        raise Conflict("It is too late to send that email. You can dismiss it.")
    ctx.store.revive_mail(mail.id, ctx.now)


def dismiss(ctx: Context, mail_id: int) -> None:
    """Give up on a failed email and take it off the list. Raises NotFound."""
    ctx.store.dismiss_mail(_failure(ctx, mail_id).id)
