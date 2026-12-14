"""A request the service turns down, with a message fit to show to a person."""


class Refused(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message
