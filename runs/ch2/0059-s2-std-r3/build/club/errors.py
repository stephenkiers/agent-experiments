"""The ways a request can be refused."""

from enum import Enum, auto


class Refusal(Enum):
    INVALID = auto()
    NOT_LOGGED_IN = auto()
    NOT_ALLOWED = auto()
    NOT_FOUND = auto()
    CONFLICT = auto()
    TOO_LARGE = auto()


class Refused(Exception):
    """A request the club turns down. The message is shown to the caller."""

    def __init__(self, reason: Refusal, message: str) -> None:
        super().__init__(message)
        self.reason = reason
        self.message = message
