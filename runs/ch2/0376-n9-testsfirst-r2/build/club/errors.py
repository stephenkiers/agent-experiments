"""Refusals: each has a fixed code for the screens and a plain message for people."""

STATUS = {"bad_request": 400, "not_logged_in": 401, "not_allowed": 403, "not_found": 404}


class Refused(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message
        self.status = STATUS.get(code, 409)


def bad(message):
    return Refused("bad_request", message)
