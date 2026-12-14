class Refused(Exception):
    """A request we will not carry out. The message is shown to the person who made it."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message
