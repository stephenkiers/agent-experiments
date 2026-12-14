"""Logging, request ids, and the one place unexpected errors are caught."""

from __future__ import annotations

import contextlib
import contextvars
import logging
import logging.handlers
import os
import uuid
from typing import Iterator

log = logging.getLogger("club")

# errors.log is kept to this size, with this many older copies.
MAX_LOG_BYTES = 1_000_000
LOG_BACKUPS = 3
TIMER_ID = "timer"

_request_id: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")


def request_id() -> str:
    """The current request's id, or '-' outside any."""
    return _request_id.get()


@contextlib.contextmanager
def request_scope(identifier: str = "") -> Iterator[str]:
    """Tag every log line written inside with one id. Keeps an id already set."""
    current = request_id()
    if current != "-" and not identifier:
        yield current
        return
    token = _request_id.set(identifier or uuid.uuid4().hex[:12])
    try:
        yield request_id()
    finally:
        _request_id.reset(token)


@contextlib.contextmanager
def log_unexpected(doing: str) -> Iterator[None]:
    """The top-level error handler: log any error with its traceback and carry on.

    Used only where one failure must not take down other work: answering a
    request, work after a change is already saved, the timer, and each email
    (a plug-in sender may raise anything). Expected errors are caught by type
    where they happen.
    """
    try:
        yield
    except Exception:
        log.exception("unexpected error while %s", doing)


class _AddRequestId(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id()
        return True


def setup_logging(data_dir: str) -> None:
    """Send problems to the terminal and DATA_DIR/errors.log. Raises OSError."""
    formatter = logging.Formatter("%(asctime)s %(levelname)s [%(request_id)s] %(message)s")
    handlers: list[logging.Handler] = [
        logging.StreamHandler(),
        logging.handlers.RotatingFileHandler(
            os.path.join(data_dir, "errors.log"), maxBytes=MAX_LOG_BYTES, backupCount=LOG_BACKUPS),
    ]
    for handler in handlers:
        handler.setFormatter(formatter)
        handler.addFilter(_AddRequestId())
        log.addHandler(handler)
    log.setLevel(logging.WARNING)
