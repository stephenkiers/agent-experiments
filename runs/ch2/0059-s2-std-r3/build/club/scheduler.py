"""Runs the timed work in the background."""

import logging
import sqlite3
import threading
from collections.abc import Callable

from club.app import App
from club.clock import ClockError

INTERVAL_SECONDS = 0.5
MAX_CONSECUTIVE_FAILURES = 60

_log = logging.getLogger(__name__)


class Scheduler:
    def __init__(self, app: App, on_give_up: Callable[[], None]) -> None:
        self._app = app
        self._on_give_up = on_give_up
        self._stopping = threading.Event()
        self._thread = threading.Thread(target=self._run, name="scheduler", daemon=True)
        self.gave_up = False

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stopping.set()
        self._thread.join(timeout=10)

    def _run(self) -> None:
        """Retry a failed round, which left nothing half done.

        After MAX_CONSECUTIVE_FAILURES rounds (about 30 seconds) stop the server, so a
        fault cannot silently stop reminders.
        """
        failures = 0
        while not self._stopping.wait(INTERVAL_SECONDS):
            try:
                self._app.run_due()
                failures = 0
            except (sqlite3.Error, OSError, ClockError):
                failures += 1
                _log.exception("timed work failed (%d of %d)", failures, MAX_CONSECUTIVE_FAILURES)
                if failures >= MAX_CONSECUTIVE_FAILURES:
                    self._give_up()
                    return
            except BaseException:
                self._give_up()
                raise

    def _give_up(self) -> None:
        self.gave_up = True
        self._on_give_up()
