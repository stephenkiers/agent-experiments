"""The current time, which ``DATA_DIR/now.txt`` overrides when present."""

from datetime import UTC, datetime
from pathlib import Path

from club import validation
from club.errors import ClockError, Invalid


class Clock:
    def __init__(self, data_dir: Path) -> None:
        self._path = data_dir / "now.txt"

    def now(self) -> datetime:
        """Return the current UTC time, reading now.txt afresh.

        Raises ClockError if the file holds no UTC time, OSError if it cannot be read.
        """
        try:
            with self._path.open("rb") as file:
                raw = file.read(64)
        except FileNotFoundError:
            return datetime.now(UTC).replace(microsecond=0)
        try:
            return validation.utc_time(raw.decode("ascii").strip(), "now.txt")
        except (UnicodeDecodeError, Invalid) as error:
            raise ClockError("now.txt does not hold a UTC time") from error
