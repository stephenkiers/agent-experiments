class Refused(Exception):
    """A call we turn down. Becomes `{"error": code, "message": message}`."""

    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


class StartupError(Exception):
    """Something the person running the server has to fix."""


def invalid(message):
    return Refused(400, "invalid_request", message)


def not_found(thing):
    return Refused(404, "not_found", f"There is no such {thing}.")
