"""Writing emails from templates, queueing them, and sending them.

An email is queued in the same transaction as the change that causes it, then
sent afterwards. If sending fails the change still stands and the email is retried.

To use a real mail service, write a class with `send(message_id, message)` that
raises SendError or OSError on failure, and set MAIL_SENDER=your_module:YourClass.
"""

from __future__ import annotations

import importlib
import json
import os
import re
import sqlite3
import string
import threading
import uuid
from datetime import datetime, timedelta
from typing import Dict, Mapping, Optional, Protocol, Sequence, Tuple

from .clock import Clock
from .config import Config
from .errors import SendError, StartupError, TemplateError
from .logs import log, log_unexpected
from .models import BookingStatus, MailKind, MailStatus, Member, OutgoingMail, QueuedMail
from .store import bookings as booking_store
from .store import mail as mail_store
from .store import members as member_store
from .store import trips as trip_store
from .store.database import Database

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates")
RETRY_MINUTES = (1, 5, 15, 60)
# How many due emails are held in memory at once.
MAIL_BATCH_SIZE = 100
MAX_SENDER_NAME_LENGTH = 200
SUBJECT_PREFIX = "Subject:"


class Sender(Protocol):
    def send(self, message_id: str, message: Dict[str, object]) -> None:
        """Deliver one email. Raise SendError or OSError if it cannot be done."""


class OutboxSender:
    """Writes each email as a JSON file in DATA_DIR/outbox/."""

    def __init__(self, data_dir: str) -> None:
        """Raises OSError if the folder cannot be made."""
        self.data_dir = data_dir
        self.outbox = os.path.join(data_dir, "outbox")
        os.makedirs(self.outbox, exist_ok=True)

    def send(self, message_id: str, message: Dict[str, object]) -> None:
        """Raises OSError."""
        os.makedirs(self.outbox, exist_ok=True)
        # Written elsewhere first so nobody ever reads half a file. The name is
        # fixed per email, so re-sending after a crash cannot make a second copy.
        temp = os.path.join(self.data_dir, f".{message_id}.tmp")
        with open(temp, "w", encoding="utf-8") as f:
            json.dump(message, f, ensure_ascii=False, indent=2)
        os.replace(temp, os.path.join(self.outbox, f"{message_id}.json"))


def load_sender(name: str, data_dir: str) -> Sender:
    """The sender named by MAIL_SENDER. Raises StartupError, or OSError for the outbox."""
    if not name or name == "outbox":
        return OutboxSender(data_dir)
    module_name, _, class_name = name.partition(":")
    if len(name) > MAX_SENDER_NAME_LENGTH or not module_name or not class_name:
        raise StartupError(f"MAIL_SENDER {name!r} is not 'outbox' or 'module:Class'")
    try:
        sender: Sender = getattr(importlib.import_module(module_name), class_name)()
    except (ImportError, AttributeError, TypeError, ValueError, OSError) as error:
        raise StartupError(f"MAIL_SENDER {name!r} could not be loaded: {error}") from error
    if not callable(getattr(sender, "send", None)):
        raise StartupError(f"MAIL_SENDER {name!r} has no send method")
    return sender


class Templates:
    """The wording in templates/, re-read for each email so edits apply at once."""

    def __init__(self, directory: str = TEMPLATE_DIR) -> None:
        """Raises TemplateError unless every kind of email has a usable template."""
        self.directory = directory
        self._last_good = {kind: self._read(kind) for kind in MailKind}

    def render(self, kind: MailKind, values: Mapping[str, object]) -> Tuple[str, str]:
        """Subject and body with the $words filled in.

        One deliberate fallback: if a template has been broken since start, its
        last good wording is used and the fault logged, so that the change being
        made is not lost.
        """
        try:
            self._last_good[kind] = self._read(kind)
        except TemplateError as error:
            log.error("using the previous wording: %s", error)
        subject, body = (string.Template(part).safe_substitute(values)
                         for part in self._last_good[kind])
        # Placeholders that came out empty would otherwise leave gaps.
        return " ".join(subject.split()), re.sub(r"\n{3,}", "\n\n", body.strip()) + "\n"

    def _read(self, kind: MailKind) -> Tuple[str, str]:
        path = os.path.join(self.directory, f"{kind.value}.txt")
        try:
            with open(path, encoding="utf-8-sig") as f:
                first, _, body = f.read().partition("\n")
        except (OSError, UnicodeError) as error:
            raise TemplateError(f"{path} cannot be read: {error}") from error
        if not first.startswith(SUBJECT_PREFIX):
            raise TemplateError(f"{path} must start with a '{SUBJECT_PREFIX}' line")
        return first[len(SUBJECT_PREFIX):].strip(), body


class Mailer:
    def __init__(self, db: Database, clock: Clock, config: Config, sender: Sender,
                 templates: Templates) -> None:
        self.db, self.clock, self.config = db, clock, config
        self.sender, self.templates = sender, templates
        self._sending = threading.Lock()

    def queue(self, conn: sqlite3.Connection, kind: MailKind, member: Member,
              values: Mapping[str, object], trip_id: Optional[int] = None,
              reply_to: Sequence[str] = ()) -> None:
        """Queue one email inside the caller's transaction.

        With no `reply_to`, replies go to the club contact: every email has one.
        Raises ClockError, OSError and sqlite3.Error.
        """
        subject, body = self.templates.render(kind, dict(values, name=member.name))
        recipients = tuple(reply_to) or (self.config.load().club_contact,)
        message = OutgoingMail(member.email, subject, body, kind, recipients)
        mail_store.insert(conn, uuid.uuid4().hex, member.id, trip_id, message, self.clock.now())

    def flush(self) -> None:
        """Send everything that is due. Must not be called inside a transaction.

        Send failures are recorded on the email, not raised. Raises ClockError,
        OSError and sqlite3.Error.
        """
        with self._sending:
            now = self.clock.now()
            last_id = 0
            while True:
                with self.db.transaction() as conn:
                    batch = mail_store.due(conn, now, last_id, MAIL_BATCH_SIZE)
                if not batch:
                    return
                for mail in batch:
                    self._deliver(mail, now)
                last_id = batch[-1].id

    def _deliver(self, mail: QueuedMail, now: datetime) -> None:
        with self.db.transaction() as conn:
            if not self._still_wanted(conn, mail, now):
                mail_store.mark_dropped(conn, mail.id)
                return
        sent, error = False, "the mail sender failed unexpectedly"
        with log_unexpected(f"sending {mail.message.kind.value} email {mail.id}"):
            try:
                self.sender.send(f"{mail.id:08d}-{mail.key}", mail.message.as_json())
                sent = True
            except (SendError, OSError) as failure:
                error = str(failure) or type(failure).__name__
                log.error("could not send %s email %s: %s", mail.message.kind.value, mail.id, error)
        if sent:
            with self.db.transaction() as conn:
                mail_store.mark_sent(conn, mail.id, now)
        else:
            self._record_failure(mail, now, error)

    def _record_failure(self, mail: QueuedMail, now: datetime, error: str) -> None:
        attempts = mail.attempts + 1
        wait = RETRY_MINUTES[min(attempts, len(RETRY_MINUTES)) - 1]
        deadline = mail.created_at + timedelta(hours=self.config.load().mail_retry_hours)
        status = MailStatus.FAILED if now >= deadline else MailStatus.PENDING
        with self.db.transaction() as conn:
            mail_store.mark_failure(conn, mail.id, status, attempts, error,
                                    now + timedelta(minutes=wait), now)

    def _still_wanted(self, conn: sqlite3.Connection, mail: QueuedMail, now: datetime) -> bool:
        """A delayed email must not arrive once it has stopped being true."""
        member = member_store.by_id(conn, mail.member_id)
        if member is None or not member.active:
            return False
        kind = mail.message.kind
        if kind not in (MailKind.REMINDER, MailKind.PLACE_FREE) or mail.trip_id is None:
            return True
        trip = trip_store.by_id(conn, mail.trip_id)
        booking = booking_store.live(conn, mail.trip_id, mail.member_id)
        open_trip = trip is not None and not trip.cancelled and trip.starts_at > now
        if kind == MailKind.PLACE_FREE:
            return open_trip and booking is not None and booking.status == BookingStatus.WAITING
        if (trip is not None and open_trip and booking is not None
                and booking.status == BookingStatus.GOING
                and booking_store.reminded_time(conn, trip.id, member.id) == trip.starts_at):
            return True
        # Forget it, so they are reminded if they get a place again.
        booking_store.forget_reminder(conn, mail.trip_id, mail.member_id)
        return False
