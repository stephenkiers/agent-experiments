"""Errors that carry an HTTP status and a sentence a member can read."""


class ClubError(Exception):
    """A request the service refuses. `message` is shown to people as it is."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


class StartupError(Exception):
    """The server cannot start with the settings or files it was given."""
