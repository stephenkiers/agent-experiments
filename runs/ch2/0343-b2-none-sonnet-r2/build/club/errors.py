class Refused(Exception):
    """A request the service will not carry out. Becomes a 4xx JSON reply."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message
