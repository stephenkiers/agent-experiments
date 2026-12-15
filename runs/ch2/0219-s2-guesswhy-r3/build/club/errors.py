"""The one exception the request handlers use to refuse a call."""


class ApiError(Exception):
    """A refused call: `status` is the HTTP code, `message` is shown to the caller as is."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def bad_request(message):
    return ApiError(400, message)


def forbidden(message):
    return ApiError(403, message)


def not_found(message):
    return ApiError(404, message)


def conflict(message):
    return ApiError(409, message)
