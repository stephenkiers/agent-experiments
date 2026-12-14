"""Delivering queued mail, and listing and resending what failed."""
from __future__ import annotations

import logging
import sqlite3
import threading
import time
from typing import Any

from . import limits, logs, notices, templates
from .context import App, Work
from .errors import ClockError, Refused
from .models import Action, Mail, MailKind, Member
from .senders import find_sender


class Mailer(threading.Thread):
    def __init__(self, app: App) -> None:
        super().__init__(daemon=True, name="mailer")
        self.app = app
        self._condition = threading.Condition()
        self._requested = 0
        self._completed = 0

    def wake(self) -> int:
        """Ask for delivery now, without waiting."""
        with self._condition:
            self._requested += 1
            self._condition.notify_all()
            return self._requested

    def flush(self) -> None:
        """Ask for delivery now, and wait a little while for it."""
        ticket = self.wake()
        with self._condition:
            self._condition.wait_for(lambda: self._completed >= ticket,
                                     limits.MAIL_WAIT_SECONDS)

    def run(self) -> None:
        while True:
            with self._condition:
                self._condition.wait_for(lambda: self._requested > self._completed,
                                         limits.MAIL_IDLE_SECONDS)
                ticket = self._requested
            try:
                self.deliver_due()
            except (sqlite3.Error, OSError, ClockError):
                logging.exception("mail delivery could not run; will try again")
                time.sleep(limits.ERROR_PAUSE_SECONDS)
            with self._condition:
                self._completed = ticket
                self._condition.notify_all()

    def deliver_due(self) -> None:
        """Try everything now due, once each, a batch at a time.

        Raises sqlite3.Error or ClockError. A message that cannot be sent is
        recorded for retry and does not raise.
        """
        last_id = 0
        while True:
            with self.app.work() as work:
                work.db.abandon_overdue_mail(work.now, limits.MAIL_ATTEMPTS_MAX)
                batch = work.db.due_mail(time.time(), last_id, limits.MAIL_BATCH)
                replies = [notices.reply_to(work, mail.trip_id) for mail in batch]
                sender = self.app.mail_sender_override or work.config.mail_sender
            for mail, reply_to in zip(batch, replies):
                self._deliver(mail, reply_to, sender)
            if len(batch) < limits.MAIL_BATCH:
                return
            last_id = batch[-1].id

    def _deliver(self, mail: Mail, reply_to: list[str], sender: str) -> None:
        context = logs.request_id.set(mail.request_id)
        subject: str | None = None
        try:
            subject, body = templates.render(mail.kind, mail.values)
            message = {"to": mail.recipient, "subject": subject, "body": body,
                       "kind": mail.kind.value, "reply_to": reply_to}
            find_sender(sender)(message, self.app.data_dir, f"{mail.id:08d}-{mail.key}")
        except Exception as error:  # a plugged-in sender may raise anything
            logging.exception("could not send mail %s (%s)", mail.id, mail.kind.value)
            delays = limits.MAIL_RETRY_SECONDS
            delay = delays[min(mail.attempts, len(delays) - 1)]
            with self.app.work() as work:
                work.db.mark_mail_failed(mail.id, subject,
                                         str(error)[:limits.ERROR_TEXT_MAX],
                                         time.time() + delay)
        else:
            with self.app.work() as work:
                work.db.mark_mail_sent(mail.id, work.now, subject)
        finally:
            logs.request_id.reset(context)


def failures(work: Work) -> list[dict[str, Any]]:
    """Mail that has not gone out despite trying. No bodies: they can hold login links."""
    return [{
        "id": mail.id, "to": mail.recipient, "subject": mail.subject,
        "kind": mail.kind.value, "trip_id": mail.trip_id, "member_id": mail.member_id,
        "created": work.when(mail.created_at), "attempts": mail.attempts,
        "error": mail.last_error, "gave_up": mail.abandoned,
        "request_id": mail.request_id,
    } for mail in work.db.failed_mail()]


def resend(work: Work, actor: Member, mail_id: int) -> None:
    """Try a failed email again from now. `actor` must be an organiser.

    Raises Refused: 404 no failed email has that id; 409 it is a login link,
    which the member should ask for afresh. Raises sqlite3.Error.
    """
    mail = work.db.mail(mail_id)
    if mail is None or mail.sent or not (mail.attempts or mail.abandoned):
        raise Refused(404, "There is no failed email with that id.")
    if mail.kind is MailKind.LOGIN:
        raise Refused(409, "Login links are not resent. The member can ask for a new one.")
    expires_at = work.now + limits.MAIL_EXPIRY_SECONDS
    trip = work.db.trip(mail.trip_id) if mail.trip_id is not None else None
    if trip is not None:
        expires_at = max(expires_at, trip.starts_at)
    work.db.requeue_mail(mail.id, expires_at)
    work.log(actor, Action.MAIL_RESEND, mail.trip_id, mail.member_id,
             {"kind": mail.kind.value})
