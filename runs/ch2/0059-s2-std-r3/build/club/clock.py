"""The current time, which DATA_DIR/now.txt can override."""

import time
from datetime import UTC, datetime
from pathlib import Path

from club import validation
from club.errors import Refused

_ATTEMPTS = 5
_PAUSE_SECONDS = 0.02


class ClockError(Exception):
    """now.txt exists but does not hold a time."""


class Clock:
    def __init__(self, data_dir: Path) -> None:
        self._override = data_dir / "now.txt"

    def now(self) -> datetime:
        """UTC, to the whole second, read afresh on every call.

        Retries briefly in case now.txt is being rewritten. Raises ClockError if it still
        holds no time, OSError if it cannot be read.
        """
        for attempt in range(1, _ATTEMPTS + 1):
            try:
                with self._override.open("rb") as handle:
                    raw = handle.read(100)
            except FileNotFoundError:
                return datetime.now(UTC).replace(microsecond=0)
            try:
                return validation.utc_time(raw.decode("ascii", "replace"), "now.txt")
            except Refused as error:
                if attempt == _ATTEMPTS:
                    raise ClockError(error.message) from error
                time.sleep(_PAUSE_SECONDS)
        raise AssertionError("unreachable")
