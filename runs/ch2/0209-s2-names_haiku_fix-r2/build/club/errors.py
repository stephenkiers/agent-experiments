"""The two kinds of error the service raises."""

# HTTP status for each refusal code the contract defines.
STATUS = {
    "bad_request": 400,
    "not_logged_in": 401,
    "not_allowed": 403,
    "not_found": 404,
    "duplicate_email": 409,
    "last_organiser": 409,
    "trip_started": 409,
    "trip_cancelled": 409,
    "no_room_for_guest": 409,
    "guest_limit": 409,
    "not_waiting": 409,
    "place_gone": 409,
}


class ApiError(Exception):
    """A refused request. `code` is one of the contract's error codes."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = STATUS[code]


class StartupError(Exception):
    """Something is wrong with the settings or data, so the server must not start."""
