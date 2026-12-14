"""Every error the service raises on purpose."""

from __future__ import annotations


class ClubError(Exception):
    """Base of the service's own errors."""


class Refused(ClubError):
    """A request we turn down. `message` is shown to the person, so keep it plain."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


class StartupError(ClubError):
    """The service cannot start. The message is one line saying why."""


class ConfigError(StartupError):
    """config.json is unreadable or wrong. Names the file and, if one is at fault, the field."""

    def __init__(self, path: str, field: str, problem: str) -> None:
        where = f"{path}: {field}" if field else path
        super().__init__(f"{where}: {problem}")
        self.path = path
        self.field = field


class ClockError(ClubError):
    """DATA_DIR/now.txt exists but does not hold a time."""


class TemplateError(ClubError):
    """An email template cannot be read or has no subject line."""


class SendError(ClubError):
    """A mail sender could not send. Plug-in senders raise this (or OSError)."""
