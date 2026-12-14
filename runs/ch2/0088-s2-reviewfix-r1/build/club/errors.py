"""The ways the service says no. Each is raised, never papered over."""


class Refused(Exception):
    """A request the service will not carry out. The message is shown to the user."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


class SettingsError(Exception):
    """config.json or an environment variable is missing, unreadable or wrong."""


class ClockError(Exception):
    """DATA_DIR/now.txt exists but does not give a time."""


class TemplateError(Exception):
    """An email template is missing, unreadable or wrong."""
