"""Threads that repeat a job until told to stop."""
import sqlite3
import threading
from typing import Callable, Optional

from .errors import ClockError
from .health import Health

# What can go wrong in normal running. Anything else is a programming error: it is left to
# end the thread, which logs it with its traceback and turns /health to 503.
EXPECTED_FAILURES = (sqlite3.Error, OSError, ClockError)


class Worker(threading.Thread):
    def __init__(self, name: str, job: Callable[[], None], interval: float, health: Health,
                 wake: Optional[threading.Event] = None) -> None:
        super().__init__(name=name, daemon=True)
        self._job, self._interval, self._health = job, interval, health
        self._wake = wake or threading.Event()
        self._stopping = threading.Event()

    def run(self) -> None:
        while not self._stopping.is_set():
            try:
                self._job()
            except EXPECTED_FAILURES as error:
                self._health.failed(self.name, error)
            else:
                self._health.succeeded(self.name)
            self._wake.wait(self._interval)
            self._wake.clear()

    def stop(self) -> None:
        """Ask the thread to finish; join() waits for it."""
        self._stopping.set()
        self._wake.set()
