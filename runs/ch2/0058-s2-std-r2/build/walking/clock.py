"""The current time, which DATA_DIR/now.txt overrides."""

from datetime import UTC, datetime
from pathlib import Path

from walking import validate
from walking.domain import Refused


class ClockError(Exception):
    """now.txt exists but does not give a time."""


class Clock:
    def __init__(self, data_dir: Path) -> None:
        self._override = data_dir / "now.txt"

    def now(self) -> datetime:
        """The time now in UTC, reading now.txt afresh.

        Raises ClockError if now.txt holds no valid time, OSError if it cannot be read.
        """
        try:
            with self._override.open("rb") as file:
                raw = file.read(100)
        except FileNotFoundError:
            return datetime.now(UTC)
        try:
            return validate.instant(raw.decode("ascii"), "now.txt")
        except (UnicodeDecodeError, Refused) as error:
            raise ClockError("now.txt does not hold an ISO 8601 UTC time") from error
