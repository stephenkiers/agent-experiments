"""The ways things can go wrong."""

from __future__ import annotations

from enum import Enum


class Refused(Exception):
    """A request we will not carry out. Becomes a 4xx reply with a plain message."""

    def __init__(self, message: str, status: int = 409) -> None:
        super().__init__(message)
        self.status = status


class StartupError(Exception):
    """The server cannot start. The message is one plain line for whoever runs it."""


class ConfigError(StartupError):
    """config.json is unreadable or wrong. Nothing is done until it is put right."""


class ClockError(Exception):
    """DATA_DIR/now.txt exists but does not give a time."""


class NotAMember(Exception):
    """A bug: something tried to act on a member who is not (or no longer) in the club."""


class MailErrorCategory(str, Enum):
    """Why an email did not go. Safe to log and show: it never quotes a mail service."""

    UNREACHABLE = "unreachable"    # the mail service could not be contacted
    REJECTED = "rejected"          # the service would not take this message
    STORAGE = "storage"            # the outbox folder could not be written
    TEMPLATE = "template"          # the file in templates/ is missing or unusable
    EXPIRED = "expired"            # too late to be worth sending
    UNEXPECTED = "unexpected"      # a fault in the sender or in this program


class MailSendError(Exception):
    """What a mail sender raises when a message has not been sent."""

    def __init__(self, category: MailErrorCategory) -> None:
        super().__init__(category.value)
        self.category = category
