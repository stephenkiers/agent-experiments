class Refused(Exception):
    """A request we turn down. The message is shown to the person, so keep it plain."""

    def __init__(self, message, status=409):
        super().__init__(message)
        self.status = status


def bad(message):
    return Refused(message, 400)
