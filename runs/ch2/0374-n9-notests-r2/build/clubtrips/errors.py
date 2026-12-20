"""Refusals that are reported to the caller as a 4xx reply."""

STATUS = {
    "bad_request": 400,
    "not_logged_in": 401,
    "not_allowed": 403,
    "not_found": 404,
}


class Refused(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = STATUS.get(code, 409)


def bad(message):
    return Refused("bad_request", message)
