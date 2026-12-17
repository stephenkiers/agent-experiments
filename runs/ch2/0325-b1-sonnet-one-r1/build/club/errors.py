"""Refusals: what a caller is told when a request cannot be done."""


class Refused(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def invalid(message):
    return Refused(400, "invalid_input", message)


def not_logged_in():
    return Refused(401, "not_logged_in", "Please log in.")


def not_allowed(message="Only an organiser can do that."):
    return Refused(403, "not_allowed", message)


def not_found(what="page"):
    return Refused(404, "not_found", f"There is no such {what}.")


def conflict(code, message):
    return Refused(409, code, message)


class StartupError(Exception):
    """A setting or file that stops the service from starting."""
