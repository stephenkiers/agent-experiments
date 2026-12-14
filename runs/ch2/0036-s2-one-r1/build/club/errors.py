class Refused(Exception):
    """A request we will not carry out. The message is shown to the caller."""

    def __init__(self, message, status=409):
        super().__init__(message)
        self.status = status
