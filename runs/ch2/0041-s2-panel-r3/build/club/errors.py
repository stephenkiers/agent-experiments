class Refused(Exception):
    """A request we turn down; the message is shown to the person."""

    def __init__(self, message, status=409):
        super().__init__(message)
        self.status = status
