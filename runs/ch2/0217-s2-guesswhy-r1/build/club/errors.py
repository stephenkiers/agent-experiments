"""The one exception handlers raise to refuse a call."""


class ApiError(Exception):
    """A refused call: becomes an HTTP status with a JSON body {"error": message}."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def bad_request(message):
    return ApiError(400, message)


def unauthorised(message="Please ask for a new login link."):
    return ApiError(401, message)


def forbidden(message="Only an organiser can do that."):
    return ApiError(403, message)


def not_found(message):
    return ApiError(404, message)


def conflict(message):
    return ApiError(409, message)
