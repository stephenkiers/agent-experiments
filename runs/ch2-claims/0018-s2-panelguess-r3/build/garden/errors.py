class Refused(Exception):
    """A request the service will not carry out. Nothing is changed."""

    def __init__(self, status, message, **extra):
        super().__init__(message)
        self.status = status
        self.body = dict(error=message, **extra)
