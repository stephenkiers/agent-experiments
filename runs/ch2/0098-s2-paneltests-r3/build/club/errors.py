class Refused(Exception):
    """A call the service turns down. The message is shown to the person."""

    status = 409

    def __init__(self, message, status=None):
        super().__init__(message)
        if status:
            self.status = status


class Invalid(Refused):
    status = 400


class NotFound(Refused):
    status = 404


class Forbidden(Refused):
    status = 403


class Unauthorised(Refused):
    status = 401
