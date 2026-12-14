class Refused(Exception):
    """A call the service will not carry out. Becomes a 4xx JSON reply."""

    def __init__(self, status, message, **extra):
        super().__init__(message)
        self.status = status
        self.body = {"error": message, **extra}
