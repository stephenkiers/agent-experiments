"""The shared refusal format.

Every refused call answers with a 4xx status and the body
``{"error": "<code>", "message": "<plain sentence>"}``. Handlers refuse a call
by raising ``ApiError`` (or one of the helpers below); the HTTP layer turns it
into the reply.
"""

# Agreed error codes and the status each one is sent with.
STATUS_FOR_CODE = {
    "invalid_input": 400,
    "not_logged_in": 401,
    "invalid_token": 401,
    "not_allowed": 403,
    "not_found": 404,
    "email_taken": 409,
    "last_organiser": 409,
    "trip_started": 409,
    "trip_cancelled": 409,
    "trip_full": 409,
    "guest_limit": 409,
    "place_gone": 409,
}


class ApiError(Exception):
    """A refusal to send back to the caller."""

    def __init__(self, code, message, status=None):
        if status is None:
            if code not in STATUS_FOR_CODE:
                raise ValueError(f"unknown error code {code!r}")
            status = STATUS_FOR_CODE[code]
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status

    def body(self):
        return {"error": self.code, "message": self.message}


def invalid_input(message):
    return ApiError("invalid_input", message)


def not_logged_in(message="Please log in first."):
    return ApiError("not_logged_in", message)


def invalid_token(message="That login has expired or is not valid. Please log in again."):
    return ApiError("invalid_token", message)


def not_allowed(message="Only an organiser can do that."):
    return ApiError("not_allowed", message)


def not_found(message="Not found."):
    return ApiError("not_found", message)


def conflict(code, message):
    """A refusal because the request clashes with the current state (409)."""
    return ApiError(code, message)
