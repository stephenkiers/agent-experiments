class Refused(Exception):
    """A request we will not carry out. `status` is the HTTP status, the message is for people."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message
