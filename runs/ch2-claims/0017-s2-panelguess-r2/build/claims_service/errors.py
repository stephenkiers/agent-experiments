"""A refused request. The message is shown to the person, so write it in plain English."""


class Refused(Exception):
    def __init__(self, status, message, **extra):
        super().__init__(message)
        self.status = status
        self.body = {"error": message, **extra}


def bad_request(message):
    return Refused(400, message)


def forbidden(message):
    return Refused(403, message)


def not_found(message):
    return Refused(404, message)


def conflict(message, **extra):
    return Refused(409, message, **extra)
