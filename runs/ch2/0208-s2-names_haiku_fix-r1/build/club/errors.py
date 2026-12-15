"""The error types used across the service."""


class ApiError(Exception):
    """A refused request.

    `status` is the HTTP status code. `message` is a plain sentence that the
    screens can show to a member as it is.
    """

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


class StartupError(Exception):
    """The service cannot start as it is set up. The message says what to fix."""
