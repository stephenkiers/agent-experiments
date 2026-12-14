"""Outgoing mail.

Mail is first queued in the database, in the same transaction as the change it
reports, and delivered afterwards. So a change is never lost because mail is
down, and a queued mail is never lost because the server stopped.

To use a real mail service, add a class with the shape of `Sender`, list it in
SENDERS, and set MAIL_SENDER to its name.
"""

from __future__ import annotations

import json
import logging
import os
import secrets
import string
import threading
from dataclasses import dataclass
from typing import Callable, Dict, List, Mapping, Optional, Protocol, Tuple

from . import limits
from .clock import Clock
from .db import Database
from .errors import TemplateError
from .models import MailKind, MailState, QueuedMail
from .store import Store

log = logging.getLogger("club")

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")

RETRY_DELAYS = (60, 5 * 60, 30 * 60, 2 * limits.SECONDS_PER_HOUR, 6 * limits.SECONDS_PER_HOUR)

DEFAULT_SUBJECT = "A message from your walking club"


@dataclass(frozen=True)
class Message:
    """One mail as handed to a sender."""

    id: str  # the same each time one mail is retried
    to: str
    subject: str
    body: str
    kind: str
    reply_to: Optional[List[str]]


class Sender(Protocol):
    """What a mail service must provide."""

    immediate: bool  # fast enough to send before replying to the request

    def send(self, message: Message) -> None:
        """Deliver, or raise. Any exception counts as a failure and is retried."""


class OutboxSender:
    """Writes each mail as a JSON file in DATA_DIR/outbox/."""

    immediate = True

    def __init__(self, data_dir: str) -> None:
        """Raises OSError if the folder can't be made."""
        self.folder = os.path.join(data_dir, "outbox")
        os.makedirs(self.folder, exist_ok=True)

    def send(self, message: Message) -> None:
        """Raises OSError. The file name is fixed per mail, so sending again after a
        crash overwrites rather than making a second one."""
        content: Dict[str, object] = {
            "to": message.to, "subject": message.subject, "body": message.body, "kind": message.kind,
        }
        if message.reply_to:
            content["reply_to"] = message.reply_to
        os.makedirs(self.folder, exist_ok=True)
        partial = os.path.join(self.folder, f".{message.id}.tmp")
        with open(partial, "w", encoding="utf-8") as handle:
            json.dump(content, handle, ensure_ascii=False, indent=2)
        os.replace(partial, os.path.join(self.folder, f"{message.id}.json"))


SENDERS: Dict[str, Callable[[str], Sender]] = {"outbox": OutboxSender}


def load_template(kind: MailKind) -> str:
    """The text of templates/<kind>.txt. Raises TemplateError."""
    path = os.path.join(TEMPLATE_DIR, f"{kind.value}.txt")
    try:
        with open(path, encoding="utf-8-sig") as handle:
            return handle.read(limits.MAX_TEMPLATE)
    except (OSError, UnicodeDecodeError) as problem:
        raise TemplateError(f"Cannot read templates/{kind.value}.txt (it must be UTF-8): {problem}") from None


def check_templates() -> None:
    """For start-up. Raises TemplateError."""
    for kind in MailKind:
        load_template(kind)


def render(kind: MailKind, values: Mapping[str, str]) -> Tuple[str, str]:
    """Fill in a template. Returns (subject, body). Raises TemplateError."""
    text = load_template(kind)
    first, _, rest = text.partition("\n")
    if first.lower().startswith("subject:"):
        subject, body = first[len("subject:"):].strip(), rest.lstrip("\n")
    else:
        subject, body = DEFAULT_SUBJECT, text
    subject = string.Template(subject).safe_substitute(values)
    filled = string.Template(body).safe_substitute(values)
    # A reworded login mail must not lose the link.
    if "link" in values and values["link"] not in filled:
        filled += f"\n{values['link']}\n"
    return " ".join(subject.split()), filled


def queue(store: Store, kind: MailKind, recipient: str, values: Mapping[str, str], *, now: int,
          expires_at: int, member_id: Optional[int] = None, trip_id: Optional[int] = None,
          reply_to: Optional[List[str]] = None) -> None:
    """Add a mail in the caller's transaction. Raises sqlite3.Error.

    An unreadable template does not stop the caller's change: the values are kept and
    the mail is filled in when it is sent, showing as a failure until then.
    """
    unrendered = None
    try:
        subject, body = render(kind, values)
    except TemplateError as problem:
        log.error("%s", problem)
        subject, body, unrendered = f"({kind.value} email)", "", json.dumps(dict(values))
    store.insert_mail(
        key=secrets.token_hex(limits.MAIL_KEY_BYTES), recipient=recipient, subject=subject, body=body,
        kind=kind, reply_to=json.dumps(reply_to) if reply_to else None, template_values=unrendered,
        member_id=member_id, trip_id=trip_id, expires_at=expires_at, now=now,
    )


def withdraw(store: Store, *, trip_id: Optional[int] = None, member_id: Optional[int] = None,
             kind: Optional[MailKind] = None) -> None:
    """Drop undelivered mail that is no longer wanted; None matches anything, but give
    a trip or a member. A mail being sent right now is only marked, so it is not
    retried if that attempt fails. Raises sqlite3.Error."""
    after_id = 0
    while batch := store.mail_matching(trip_id, member_id, kind, after_id):
        for mail in batch:
            if mail.state is MailState.SENDING:
                store.mark_withdrawn(mail.id)
            else:
                _discard(store, mail)
        after_id = batch[-1].id


def _discard(store: Store, mail: QueuedMail) -> None:
    """Delete a mail that never went. A reminder is also forgotten, so it can be sent
    if the person books again."""
    store.delete_mail(mail.id)
    if mail.kind is MailKind.REMINDER and mail.trip_id is not None and mail.member_id is not None:
        store.forget_reminder(mail.trip_id, mail.member_id)


class Mailer:
    """Delivers queued mail. Safe to share between threads."""

    def __init__(self, db: Database, clock: Clock, sender: Sender) -> None:
        self.db = db
        self.clock = clock
        self.sender = sender
        self._sending = threading.Lock()

    def deliver_due(self) -> None:
        """Send one batch of the mail that is due. Call outside any transaction.

        A failure to send is recorded on the mail, not raised. Raises ClockError or
        sqlite3.Error.
        """
        with self._sending:
            now = self.clock.now()
            with self.db.transaction() as store:
                # Only this method sends, one call at a time, so anything still claimed
                # was interrupted (a stop or a database error) and goes back in the queue.
                store.release_interrupted_mail()
                due = store.due_mail_ids(now, limits.MAIL_BATCH)
            for mail_id in due:
                self._deliver(mail_id, now)

    def _deliver(self, mail_id: int, now: int) -> None:
        with self.db.transaction() as store:
            mail = store.claim_mail(mail_id)
        if mail is None:
            return
        # A mail that failed and is now out of date is not worth sending late.
        if mail.attempts and now >= mail.expires_at:
            self._failed(mail, now, mail.error, tried=False)
            return
        # The database is not locked while sending: a slow service must not stall requests.
        try:
            self.sender.send(self._message(mail))
        except Exception as problem:  # a sender may raise anything; it is recorded, not lost
            error = f"{type(problem).__name__}: {problem}"
            log.error("Could not send %s mail (queue id %s, trip %s, member %s): %s",
                      mail.kind.value, mail.id, mail.trip_id, mail.member_id, error)
            self._failed(mail, now, error, tried=True)
            return
        with self.db.transaction() as store:
            store.delete_mail(mail.id)

    def _message(self, mail: QueuedMail) -> Message:
        subject, body = mail.subject, mail.body
        if mail.template_values is not None:
            subject, body = render(mail.kind, json.loads(mail.template_values))
        return Message(
            id=f"{mail.id:08d}-{mail.key}", to=mail.recipient, subject=subject, body=body,
            kind=mail.kind.value, reply_to=json.loads(mail.reply_to) if mail.reply_to else None,
        )

    def _failed(self, mail: QueuedMail, now: int, error: Optional[str], *, tried: bool) -> None:
        attempts = mail.attempts + (1 if tried else 0)
        state = MailState.GAVE_UP if now >= mail.expires_at else MailState.QUEUED
        next_try = now + RETRY_DELAYS[min(attempts, len(RETRY_DELAYS)) - 1]
        with self.db.transaction() as store:
            current = store.mail(mail.id)
            if current is None:
                return
            if current.withdrawn:
                _discard(store, current)
                return
            store.record_failure(mail.id, state, attempts, error, next_try)
            store.trim_given_up_mail(limits.MAX_GIVEN_UP_MAIL)


def failures(store: Store, limit: int, offset: int) -> Dict[str, object]:
    """Mail that has failed, whether still retrying or given up. Raises sqlite3.Error.

    No bodies: a login mail's body would let the reader log in as that member.
    """
    found = [
        {"to": mail.recipient, "subject": mail.subject, "kind": mail.kind.value,
         "attempts": mail.attempts, "error": mail.error, "gave_up": mail.state is MailState.GAVE_UP}
        for mail in store.failed_mail(limit, offset)
    ]
    return {"failures": found, "next_offset": offset + limit if len(found) == limit else None}
