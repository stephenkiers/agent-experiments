class Refused(Exception):
    """A request we turn down, with the HTTP status and a message fit to show."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message
