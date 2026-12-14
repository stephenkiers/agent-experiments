class Refused(Exception):
    """A request the service turns down. The message is shown to the person."""

    def __init__(self, message, status=409):
        super().__init__(message)
        self.status = status


class StartupError(Exception):
    """Something in the set-up stops the service from starting."""
