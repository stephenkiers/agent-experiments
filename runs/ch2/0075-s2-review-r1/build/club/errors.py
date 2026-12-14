class Refused(Exception):
    """A request we turn down. Becomes a 4xx reply with a JSON body."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message
