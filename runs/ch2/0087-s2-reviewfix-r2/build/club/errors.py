"""What can go wrong. api.py decides which HTTP status each one becomes."""


class Refused(Exception):
    """A request we turn down. The message is shown to the person who made it."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class InvalidInput(Refused):
    """Something sent to us is missing, unknown or badly formed."""


class NotLoggedIn(Refused):
    """No valid session or login link."""


class NotAllowed(Refused):
    """Logged in, but this is for someone else to do."""


class NotFound(Refused):
    """There is no such thing."""


class Conflict(Refused):
    """The request makes sense but the current state does not allow it."""


class ClockError(Exception):
    """DATA_DIR/now.txt exists but does not give a time."""


class ConfigError(Exception):
    """The settings are unusable and there is no earlier good copy."""


class MailError(Exception):
    """A mail sender could not send. Senders raise this or OSError."""


class TemplateError(MailError):
    """An email's wording file is missing or has a mistake in it."""
