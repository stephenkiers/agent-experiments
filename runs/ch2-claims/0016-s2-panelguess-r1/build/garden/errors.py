"""A refused request. Raising one undoes anything the request had changed."""


class Refused(Exception):
    def __init__(self, status, message, **extra):
        super().__init__(message)
        self.status = status
        self.body = {"error": message, **extra}
