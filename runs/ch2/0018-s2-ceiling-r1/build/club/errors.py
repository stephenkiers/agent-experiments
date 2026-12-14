"""Errors that are shown to people."""


class Refusal(Exception):
    """A request we will not carry out.

    The message goes to the screen as it is, so it must be a full, plain sentence
    with no code or field names in it.
    """

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


class StartupError(Exception):
    """Something that stops the server from starting. Printed as one line."""
