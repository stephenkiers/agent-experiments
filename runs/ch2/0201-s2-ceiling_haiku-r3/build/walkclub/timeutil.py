"""Time handling. Everything is stored and sent as UTC, written as 2027-05-01T08:00:00Z."""

import os
from datetime import datetime, timezone

ISO_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def parse_utc(text):
    """Parse an ISO 8601 timestamp. A timestamp with no offset is taken as UTC.

    Raises ValueError if the text is not a timestamp.
    """
    if not isinstance(text, str):
        raise ValueError("not a string")
    value = text.strip()
    if value[-1:] in ("Z", "z"):
        value = value[:-1] + "+00:00"
    moment = datetime.fromisoformat(value)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).replace(microsecond=0)


def format_utc(moment):
    return moment.astimezone(timezone.utc).strftime(ISO_FORMAT)


class Clock:
    """The current time. `DATA_DIR/now.txt`, when it exists, sets the time.

    The file is read on every call, so the tests can move the clock by rewriting it.
    """

    def __init__(self, data_dir):
        self._path = os.path.join(data_dir, "now.txt")

    def now(self):
        if not os.path.exists(self._path):
            return datetime.now(timezone.utc).replace(microsecond=0)
        with open(self._path, encoding="utf-8") as handle:
            text = handle.read()
        try:
            return parse_utc(text)
        except ValueError as error:
            raise RuntimeError(
                f"The time in {self._path} is not an ISO 8601 time: {text.strip()!r}"
            ) from error
