"""Errors that become a refused HTTP call."""


class ApiError(Exception):
    """A refused call: an HTTP status, a stable code and a plain sentence for people."""

    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def invalid(message):
    return ApiError(400, "invalid_input", message)


def not_found(message="That doesn't exist."):
    return ApiError(404, "not_found", message)


def not_allowed(message="Only an organiser can do that."):
    return ApiError(403, "not_allowed", message)
