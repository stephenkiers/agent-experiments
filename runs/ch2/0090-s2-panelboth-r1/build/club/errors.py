"""Refusals: every call that is turned down raises one of these."""


class Refused(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def invalid(message):
    return Refused(400, "invalid_input", message)


def not_logged_in():
    return Refused(401, "not_logged_in", "Please log in first.")


def not_allowed(message="Only an organiser can do that."):
    return Refused(403, "not_allowed", message)


def not_found(message="There is nothing here."):
    return Refused(404, "not_found", message)


def conflict(code, message):
    return Refused(409, code, message)
