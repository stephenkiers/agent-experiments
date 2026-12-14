"""Refusals that are sent back to the caller as {"error", "message"}."""


class Refused(Exception):
    status = 400

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


class BadInput(Refused):
    status = 400


class NotLoggedIn(Refused):
    status = 401


class Forbidden(Refused):
    status = 403


class NotFound(Refused):
    status = 404


class Conflict(Refused):
    """The request makes sense but the current state rules it out."""
    status = 409
