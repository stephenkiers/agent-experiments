"""Exceptions shared across the club package."""


class ApiError(Exception):
    """A refusal, sent back to the caller as an HTTP status and a plain message."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


class StartupError(Exception):
    """The server must not start. The message is printed as one plain line."""


class ClockError(Exception):
    """The clock file exists but cannot be read."""
