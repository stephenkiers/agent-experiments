class Refused(Exception):
    """A request the service turns down, with the HTTP status and a plain reason."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message
