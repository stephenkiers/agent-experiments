"""The one way to refuse a call: raise ApiError with an agreed code."""

STATUS_BY_CODE = {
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
    """A refused call. The reply is {"error": code, "message": message}."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = STATUS_BY_CODE[code]
