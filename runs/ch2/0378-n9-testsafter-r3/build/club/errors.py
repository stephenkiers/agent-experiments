class Refused(Exception):
    """A call we turn down. Becomes {"error": code, "message": ...} with the given status."""

    def __init__(self, code, message, status=409):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def bad_request(message):
    return Refused("bad_request", message, 400)


def not_found(what):
    return Refused("not_found", f"There is no such {what}.", 404)
