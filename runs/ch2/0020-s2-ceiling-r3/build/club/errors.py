class Refusal(Exception):
    """A request we will not carry out. The message is shown to members as it is,
    so write it as a plain, full sentence with no field or code names."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


class StartupError(Exception):
    """A reason not to start at all, printed as one line."""
