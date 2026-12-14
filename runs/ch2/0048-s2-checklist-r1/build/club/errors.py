class Refused(Exception):
    """A request we will not carry out. The message is shown to the person."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message
