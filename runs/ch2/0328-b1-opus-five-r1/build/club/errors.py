"""The shared refusal format.

Every refused call replies with a 4xx status and the body
``{"error": "<code>", "message": "<plain sentence>"}``.  Raise ``ApiError``
anywhere inside a request handler; the HTTP layer turns it into that reply.
The status follows from the code, so callers only choose the code and wording.
"""

INVALID_INPUT = "invalid_input"
NOT_LOGGED_IN = "not_logged_in"
INVALID_TOKEN = "invalid_token"
NOT_ALLOWED = "not_allowed"
NOT_FOUND = "not_found"
EMAIL_TAKEN = "email_taken"
LAST_ORGANISER = "last_organiser"
TRIP_STARTED = "trip_started"
TRIP_CANCELLED = "trip_cancelled"
TRIP_FULL = "trip_full"
GUEST_LIMIT = "guest_limit"
PLACE_GONE = "place_gone"

STATUS_FOR_CODE = {
    INVALID_INPUT: 400,
    NOT_LOGGED_IN: 401,
    INVALID_TOKEN: 401,
    NOT_ALLOWED: 403,
    NOT_FOUND: 404,
    EMAIL_TAKEN: 409,
    LAST_ORGANISER: 409,
    TRIP_STARTED: 409,
    TRIP_CANCELLED: 409,
    TRIP_FULL: 409,
    GUEST_LIMIT: 409,
    PLACE_GONE: 409,
}


class ApiError(Exception):
    """A refusal to send back to the caller."""

    def __init__(self, code, message):
        if code not in STATUS_FOR_CODE:
            raise ValueError(f"unknown error code {code!r}")
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = STATUS_FOR_CODE[code]

    def body(self):
        return {"error": self.code, "message": self.message}
