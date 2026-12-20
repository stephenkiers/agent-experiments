class Refused(Exception):
    """A request we turn down: an HTTP status, a short code and a sentence for a person."""

    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def invalid(message):
    return Refused(400, "invalid_request", message)
