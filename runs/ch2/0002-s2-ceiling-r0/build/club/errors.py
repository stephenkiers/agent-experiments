"""Errors that are shown to people."""


class StartupError(Exception):
    """The server cannot start. The text is printed as one line."""


class Refused(Exception):
    """A request is turned down. The message is shown to members as it is."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message
