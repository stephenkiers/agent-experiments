"""A refused request. The web layer turns it into a JSON reply."""


class Refused(Exception):
    status = 400

    def __init__(self, message, status=None):
        super().__init__(message)
        if status:
            self.status = status


def not_found(what):
    return Refused(f"no such {what}", 404)


def conflict(message):
    return Refused(message, 409)
