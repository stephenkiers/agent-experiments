"""Errors the rest of the service raises on purpose."""


class ApiError(Exception):
    """A refused call. The web layer sends it as an HTTP status and a JSON body."""

    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


class StartupError(Exception):
    """The server cannot start. The message says what to fix."""
