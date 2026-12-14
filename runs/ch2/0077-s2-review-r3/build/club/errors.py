"""A refused call. The web layer turns it into a 4xx JSON reply."""


class Refused(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message
