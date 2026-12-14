"""Typed errors. Nothing here knows about HTTP; web.py chooses the status codes."""


class Refused(Exception):
    """A request we will not carry out. The message is shown to the person who asked."""


class Invalid(Refused):
    """The request is malformed."""


class NotLoggedIn(Refused):
    """No valid session or login link."""


class Forbidden(Refused):
    """The person is not allowed to do this."""


class NotFound(Refused):
    """What was asked about does not exist."""


class Conflict(Refused):
    """The request is well formed but the club's rules or current state rule it out."""


class StartupError(Exception):
    """The environment or data folder is unusable, so the server must not start."""


class ConfigError(StartupError):
    """config.json cannot be read or holds a setting we will not accept."""


class ClockError(Exception):
    """now.txt exists but does not give a usable time."""


class TemplateError(Exception):
    """An email template is missing or broken."""


class SendError(Exception):
    """A mail sender could not send. Senders raise this or OSError."""
