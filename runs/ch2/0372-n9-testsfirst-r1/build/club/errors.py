"""Refusals, and the error file the person running the service reads."""
import datetime
import os
import sys
import traceback


class Refused(Exception):
    """A request we turn down. The message is shown to members as it is."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def record(data_dir, context, exc=None):
    """Append a problem to DATA_DIR/errors.log (never raises)."""
    stamp = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    text = f"{stamp} {context}\n"
    if exc is not None:
        text += "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    try:
        with open(os.path.join(data_dir, "errors.log"), "a", encoding="utf-8") as f:
            f.write(text)
    except OSError:
        print(text, file=sys.stderr)
