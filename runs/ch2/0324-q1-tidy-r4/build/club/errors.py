"""The two ways things can be turned down."""


class SetupError(Exception):
    """The server cannot start. The text is shown to whoever started it."""


class Refused(Exception):
    """A request is turned down. The message is shown to members as it is,
    so write full plain sentences with no field or code names."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message
