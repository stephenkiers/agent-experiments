class Refused(Exception):
    """A request we turn down. The message is shown to members exactly as written."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


class StartupError(Exception):
    """Something that stops the service from starting at all."""
