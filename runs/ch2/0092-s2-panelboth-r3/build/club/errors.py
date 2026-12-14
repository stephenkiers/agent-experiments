"""Refusals that are turned into JSON replies."""


class Refused(Exception):
    """A call we will not carry out. `message` is plain English, fit to show a member."""

    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def bad_input(message):
    return Refused(400, "bad_input", message)


def not_logged_in(message="Please log in."):
    return Refused(401, "not_logged_in", message)


def forbidden(message="Only an organiser can do that."):
    return Refused(403, "not_allowed", message)


def not_found(message="Not found."):
    return Refused(404, "not_found", message)


def clash(code, message):
    return Refused(409, code, message)


class StartupError(Exception):
    """The server cannot start; the message says what to fix."""
