"""Every log line carries the id of the request that caused it."""
from __future__ import annotations

import logging
import sys
import uuid
from contextvars import ContextVar

from . import limits

BACKGROUND = "background"
request_id: ContextVar[str] = ContextVar("request_id", default=BACKGROUND)


def new_request_id() -> str:
    value = uuid.uuid4().hex[:limits.REQUEST_ID_LENGTH]
    request_id.set(value)
    return value


class _AddRequestId(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id.get()
        return True


def set_up() -> None:
    handler = logging.StreamHandler(sys.stderr)
    handler.addFilter(_AddRequestId())
    handler.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)s [%(request_id)s] %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler])
