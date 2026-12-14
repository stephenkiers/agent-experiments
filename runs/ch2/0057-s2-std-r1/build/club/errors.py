"""Every way a call can be refused, and the failures of the service itself."""

from http import HTTPStatus


class Refused(Exception):
    """A call that is turned down. ``message`` is safe to show to the caller."""

    status: HTTPStatus = HTTPStatus.BAD_REQUEST

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class Invalid(Refused):
    status = HTTPStatus.BAD_REQUEST


class NotLoggedIn(Refused):
    status = HTTPStatus.UNAUTHORIZED


class Forbidden(Refused):
    status = HTTPStatus.FORBIDDEN


class NotFound(Refused):
    status = HTTPStatus.NOT_FOUND


class Conflict(Refused):
    status = HTTPStatus.CONFLICT


class TooLarge(Refused):
    status = HTTPStatus.REQUEST_ENTITY_TOO_LARGE


class TooMany(Refused):
    status = HTTPStatus.TOO_MANY_REQUESTS


class ConfigError(Exception):
    """The environment or config file is unusable; the server must not start."""


class ClockError(Exception):
    """``now.txt`` exists but does not hold a UTC time."""


class StoredDataError(Exception):
    """The database holds something this code did not write."""
