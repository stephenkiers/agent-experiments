class Refused(Exception):
    """A request we will not carry out: an HTTP 4xx status and a reason."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message
