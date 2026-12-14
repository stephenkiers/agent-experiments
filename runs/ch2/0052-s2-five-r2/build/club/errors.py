class ApiError(Exception):
    """A refused call. The message is shown to the person, so write it plainly."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message
