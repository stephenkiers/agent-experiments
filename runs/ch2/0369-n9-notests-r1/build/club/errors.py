class Refused(Exception):
    """A request we won't carry out. The message is shown to members as it is."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def bad_input(message):
    return Refused(400, message)


def not_found(message):
    return Refused(404, message)


def conflict(message):
    return Refused(409, message)
