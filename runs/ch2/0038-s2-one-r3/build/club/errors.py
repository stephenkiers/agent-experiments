class Refused(Exception):
    """A request the service will not carry out; the message is shown to the user."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message
