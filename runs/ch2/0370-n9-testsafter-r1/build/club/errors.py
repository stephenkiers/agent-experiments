"""Refused requests, and the error file."""
import os
import sys
from datetime import datetime, timezone


class Refused(Exception):
    """A request we won't carry out. The message is shown to members as it is."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def record(data_dir, text):
    """Append to DATA_DIR/errors.log. Never put addresses or tokens in `text`."""
    line = f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ} {text.rstrip()}\n"
    sys.stderr.write(line)
    try:
        with open(os.path.join(data_dir, "errors.log"), "a", encoding="utf-8") as handle:
            handle.write(line)
    except OSError:
        pass
