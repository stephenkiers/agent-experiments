class Refused(Exception):
    """A request we turn down. `status` is the HTTP status, the text is shown to the user."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message
