class Refused(Exception):
    """A request we turn down. Becomes {"error": code, "message": message}."""

    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def bad_request(message, code="bad_request"):
    return Refused(400, code, message)


def not_found(what):
    return Refused(404, "not_found", f"There is no such {what}.")


def conflict(code, message):
    return Refused(409, code, message)
