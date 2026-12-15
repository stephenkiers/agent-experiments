"""The one error type handlers raise to refuse a call."""


class ApiError(Exception):
    """A refused call. `message` is a full plain sentence a member can read."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def bad_input(message):
    return ApiError(400, message)


def unauthorised(message):
    return ApiError(401, message)


def forbidden(message):
    return ApiError(403, message)


def not_found(message):
    return ApiError(404, message)


def conflict(message):
    return ApiError(409, message)
