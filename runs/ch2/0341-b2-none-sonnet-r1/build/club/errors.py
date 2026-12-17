class ApiError(Exception):
    """A refused request: an HTTP status and a message for the reply."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message
