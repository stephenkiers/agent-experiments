"""Sends queued mail: load it, send it outside any transaction, record what happened."""
import logging
import re
import secrets
import threading
from dataclasses import dataclass
from datetime import timedelta
from typing import Callable, ContextManager, Dict, List, Optional

from . import templates
from .auth import digest
from .errors import SendError, TemplateError
from .limits import MAIL_BATCH, MAIL_MAX_BATCHES, MAX_ERROR_LENGTH, TOKEN_BYTES
from .mail_rules import Obsolete, next_attempt, why_obsolete
from .models import Mail, MailKind, MailState, Message
from .senders import Sender
from .unit import Unit

log = logging.getLogger(__name__)

NOT_SENT_IN_TIME = "not sent while it was still of use"


@dataclass(frozen=True)
class Envelope:
    """Everything needed to send one mail once the transaction is closed."""
    mail: Mail
    to: str
    reply_to: List[str]
    words: Dict[str, str]
    token: str  # login mail only; it exists nowhere else in plain form


def safe_error(error: Exception, secrets_to_hide: List[str]) -> str:
    """An error fit to store and print: one short line with no links, tokens or passwords."""
    text = f"{type(error).__name__}: {error}"
    for secret in filter(None, secrets_to_hide):
        text = text.replace(secret, "[hidden]")
    text = re.sub(r"[a-z]+://\S+", "[address]", text)
    if not isinstance(error, TemplateError):
        text = re.sub(r"[A-Za-z0-9_+=-]{32,}", "[hidden]", text)
    text = "".join(c if c.isprintable() else " " for c in text)
    return " ".join(text.split())[:MAX_ERROR_LENGTH]


class Mailer:
    def __init__(self, transaction: Callable[[], ContextManager[Unit]], sender: Sender) -> None:
        self._transaction = transaction
        self.sender = sender
        self.wake = threading.Event()
        self._sending = threading.Lock()  # stops two threads sending the same mail

    def after_change(self) -> None:
        if getattr(self.sender, "instant", False):
            self.send_due()
        else:
            self.wake.set()

    def send_due(self) -> None:
        """Send all mail that is due. Raises sqlite3.Error or ClockError; a failed send
        is recorded and retried instead of raised."""
        with self._sending:
            for _ in range(MAIL_MAX_BATCHES):
                with self._transaction() as unit:
                    due = unit.repo.due_mail_ids(unit.now, MAIL_BATCH)
                for mail_id in due:
                    self._deliver(mail_id)
                if len(due) < MAIL_BATCH:
                    return

    def _deliver(self, mail_id: int) -> None:
        envelope = self._prepare(mail_id)
        if envelope is None:
            return
        subject: Optional[str] = None
        try:  # outside any transaction: a slow mail service must not block the club
            subject, body = templates.render(envelope.mail.kind, envelope.words)
            self.sender.send(mail_id, Message(envelope.to, subject, body, envelope.mail.kind,
                                              envelope.reply_to))
        except (TemplateError, SendError, OSError) as error:
            self._record_failure(envelope, subject, error)
        else:
            self._record_success(mail_id, subject)

    def _prepare(self, mail_id: int) -> Optional[Envelope]:
        with self._transaction() as unit:
            mail = unit.repo.mail(mail_id)
            if mail is None or mail.state is not MailState.PENDING:
                return None
            reason = why_obsolete(unit, mail)
            if reason is Obsolete.SUPERSEDED:
                unit.repo.close_mail(mail.id, MailState.DROPPED)
            elif reason is Obsolete.TOO_LATE:  # stays listed for organisers
                unit.repo.close_mail(mail.id, MailState.UNDELIVERED,
                                     error=mail.last_error or NOT_SENT_IN_TIME)
            if reason is not None:
                return None
            return _envelope(unit, mail)

    def _record_success(self, mail_id: int, subject: Optional[str]) -> None:
        with self._transaction() as unit:
            unit.repo.close_mail(mail_id, MailState.SENT, subject=subject, attempted_at=unit.now)

    def _record_failure(self, envelope: Envelope, subject: Optional[str],
                        error: Exception) -> None:
        reason = safe_error(error, [envelope.token, envelope.words.get("link", "")])
        log.warning("job=mail mail_id=%d kind=%s not sent: %s", envelope.mail.id,
                    envelope.mail.kind.value, reason)
        with self._transaction() as unit:
            if envelope.token:
                unit.repo.delete_token(digest(envelope.token))
            when = next_attempt(unit, envelope.mail)
            if when is None:
                unit.repo.close_mail(envelope.mail.id, MailState.UNDELIVERED, subject=subject,
                                     error=reason, attempted_at=unit.now)
            else:
                unit.repo.retry_mail(envelope.mail.id, subject, reason, unit.now, when)


def _envelope(unit: Unit, mail: Mail) -> Envelope:
    """Fill in what is only known at sending time: addresses, and the login link."""
    member = None if mail.member_id is None else unit.repo.member(mail.member_id)
    contacts = [] if mail.trip_id is None else unit.repo.contacts(mail.trip_id)
    words = dict(mail.context)
    token = ""
    if mail.kind is MailKind.LOGIN and member is not None:
        token = secrets.token_urlsafe(TOKEN_BYTES)
        days = unit.settings.login_link_days
        unit.repo.add_token(digest(token), member.id, mail.created_at + timedelta(days=days))
        words.update(link=f"{unit.settings.site_url}/login?token={token}", days=str(days))
    return Envelope(mail, member.email if member else mail.to_addr,
                    [c.email for c in contacts] or [unit.club_contact()], words, token)
