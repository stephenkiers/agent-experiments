class Refused(Exception):
    """A request the service will not carry out. The message is shown to the caller."""

    def __init__(self, message, status=409):
        super().__init__(message)
        self.message = message
        self.status = status


def bad_request(message):
    return Refused(message, 400)


def forbidden(message="Only an organiser can do that."):
    return Refused(message, 403)


def not_found(message):
    return Refused(message, 404)
