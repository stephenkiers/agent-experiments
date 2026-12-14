class Refused(Exception):
    """A request we turn down. The message is shown to the person who asked.

    `status` is the HTTP status; `extra` is added to the JSON reply.
    """

    def __init__(self, message, status=409, **extra):
        super().__init__(message)
        self.status = status
        self.body = {"error": message, **extra}


class StartupError(Exception):
    """Something that stops the server starting; the message says how to fix it."""
