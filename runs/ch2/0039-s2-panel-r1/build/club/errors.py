class Refused(Exception):
    """A request the service will not carry out. The message is shown to the caller."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message
