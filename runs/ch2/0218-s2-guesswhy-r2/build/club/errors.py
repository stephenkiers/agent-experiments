"""The one exception handlers raise to refuse a request."""


class ApiError(Exception):
    """A refused request: becomes a 4xx reply with {"error": message}."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def bad_request(message):
    return ApiError(400, message)


def unauthorised(message="Please log in again."):
    return ApiError(401, message)


def forbidden(message="Only organisers can do that."):
    return ApiError(403, message)


def not_found(message="Not found."):
    return ApiError(404, message)


def conflict(message):
    return ApiError(409, message)
