"""Refusals. Each carries an HTTP status and a plain English sentence for the person."""


class Refused(Exception):
    status = 400

    def __init__(self, message, status=None):
        super().__init__(message)
        self.message = message
        if status:
            self.status = status


def not_found(what):
    return Refused(f"There is no such {what}.", 404)


def conflict(message):
    return Refused(message, 409)
