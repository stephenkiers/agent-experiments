"""Puts the request id, and the trip or member concerned, on every log line."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Iterator

_request_id: ContextVar[str] = ContextVar("request_id", default="-")
_concerning: ContextVar[str] = ContextVar("concerning", default="")

FORMAT = "%(asctime)s %(levelname)s [%(request_id)s%(concerning)s] %(message)s"


class _Tags(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        """Add the tags. Keeps every record."""
        record.__dict__.update(request_id=_request_id.get(), concerning=_concerning.get())
        return True


def configure() -> None:
    """Send all logging to standard error, tagged. Call once at start-up."""
    handler = logging.StreamHandler()
    handler.addFilter(_Tags())
    handler.setFormatter(logging.Formatter(FORMAT))
    logging.basicConfig(level=logging.INFO, handlers=[handler])


@contextmanager
def tagged(request_id: str) -> Iterator[None]:
    """Everything logged inside carries this id."""
    first, second = _request_id.set(request_id), _concerning.set("")
    try:
        yield
    finally:
        _request_id.reset(first)
        _concerning.reset(second)


def concerns(kind: str, number: int) -> None:
    """Note a trip or member on later lines of the current request."""
    _concerning.set(f"{_concerning.get()} {kind}={number}")
