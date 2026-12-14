class Refused(Exception):
    """A request we turn down. The message is shown to the person using the screens."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message
