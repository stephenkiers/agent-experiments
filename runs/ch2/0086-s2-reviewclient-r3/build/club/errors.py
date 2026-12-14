"""Every error this service raises on purpose."""

from __future__ import annotations


class ClubError(Exception):
    """Base class."""


class Refused(ClubError):
    """A request we turn down. The message is shown to the person who made it."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


class SettingsError(ClubError):
    """An environment variable is missing or unusable."""


class ConfigError(ClubError):
    """DATA_DIR/config.json is missing or unusable."""


class ClockError(ClubError):
    """DATA_DIR/now.txt is there but doesn't hold a time."""


class TemplateError(ClubError):
    """A file in templates/ cannot be read."""


def bad_request(message: str) -> Refused:
    """400: the request is wrong."""
    return Refused(400, message)


def unauthorised(message: str) -> Refused:
    """401: not logged in."""
    return Refused(401, message)


def forbidden(message: str = "Only organisers can do that.") -> Refused:
    """403: not allowed."""
    return Refused(403, message)


def not_found(message: str) -> Refused:
    """404: no such thing."""
    return Refused(404, message)


def conflict(message: str) -> Refused:
    """409: not possible as things stand."""
    return Refused(409, message)
