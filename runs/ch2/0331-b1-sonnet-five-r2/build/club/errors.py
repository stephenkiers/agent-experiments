"""The one way to refuse a call, and the one way to refuse to start."""

# Every refusal code and its HTTP status. Replies are {"error": code, "message": sentence}.
STATUS = {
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


class Refusal(Exception):
    """Raise from a request handler. Everything the handler wrote is rolled back."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = STATUS[code]


class StartupError(Exception):
    """A bad setting. The message names it."""
