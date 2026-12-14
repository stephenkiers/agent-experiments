class Refused(Exception):
    """A request the service will not carry out. The message is shown to the caller."""

    def __init__(self, message, status=409):
        super().__init__(message)
        self.status = status


class StartupError(Exception):
    """A problem that stops the service from starting."""
