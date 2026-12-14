"""Refusals that are reported to the caller as a 4xx reply."""


class Refused(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def bad_request(message):
    return Refused(400, message)


def not_found(message):
    return Refused(404, message)


def conflict(message):
    return Refused(409, message)
