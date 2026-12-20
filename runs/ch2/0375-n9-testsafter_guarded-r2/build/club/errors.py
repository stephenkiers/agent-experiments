"""Refusals sent back to the caller as {"error": code, "message": text}."""

STATUS = {
    "bad_request": 400,
    "not_logged_in": 401,
    "not_allowed": 403,
    "not_found": 404,
    "duplicate_email": 409,
    "last_organiser": 409,
    "trip_started": 409,
    "trip_cancelled": 409,
    "signups_closed": 409,
    "no_room_for_guest": 409,
    "guest_limit": 409,
    "not_waiting": 409,
    "place_gone": 409,
    "waiting_list_full": 409,
}


class Refused(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = STATUS[code]


def bad(message):
    return Refused("bad_request", message)
