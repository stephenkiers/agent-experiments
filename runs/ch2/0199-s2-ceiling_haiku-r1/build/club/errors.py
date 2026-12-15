"""The refusal exception. Its message is a plain sentence a member can read."""


class ApiError(Exception):
    """A call the server refuses. `status` is the HTTP status; `message` goes to the caller."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message
