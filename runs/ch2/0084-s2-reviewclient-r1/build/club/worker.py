"""The background thread that does timed work and sends mail."""

from __future__ import annotations

import logging
import threading
import traceback
from collections.abc import Callable

from . import bookings, limits, mail
from .app import App
from .errors import ClockError, ConfigError


class Worker(threading.Thread):
    """Does timed work, and is the only thing that sends mail.

    The two are run separately, so that one failing does not stop the other. Failures are
    counted and tried again; repeated ones make `healthy` false.
    """

    def __init__(self, app: App, sender: mail.Sender) -> None:
        super().__init__(daemon=True)
        self.app = app
        self.sender = sender
        self._wake = threading.Event()
        self._stopping = threading.Event()
        self._done = threading.Condition()
        self._started_passes = 0
        self._finished_passes = 0
        self._failures: dict[str, int] = {}

    @property
    def healthy(self) -> bool:
        """False once either job has failed several times running."""
        return all(count < limits.UNHEALTHY_AFTER_FAILURES
                   for count in list(self._failures.values()))

    def run(self) -> None:
        """Loop until stop(). No ordinary exception ends it."""
        while not self._stopping.is_set():
            self._wake.wait(limits.TICK_SECONDS)
            self._wake.clear()
            with self._done:
                self._started_passes += 1
            self._run_job("timed work", self._timed_work)
            self._run_job("mail delivery", self._send_mail)
            with self._done:
                self._finished_passes = self._started_passes
                self._done.notify_all()

    def _timed_work(self) -> None:
        with self.app.unit() as unit:
            bookings.do_timed_work(unit)

    def _send_mail(self) -> None:
        if mail.deliver_due(self.app, self.sender):
            self._wake.set()  # more than a batch: carry straight on

    def _run_job(self, name: str, job: Callable[[], None]) -> None:
        try:
            job()
        except (ConfigError, ClockError) as error:
            self._note_failure(name, str(error))
        except Exception as error:
            # The thread must outlive any fault, or reminders stop for good. The message is
            # not logged, as one from a mail service could hold credentials.
            frames = "".join(traceback.format_tb(error.__traceback__))
            self._note_failure(name, f"{type(error).__name__}\n{frames}")
        else:
            self._failures[name] = 0

    def _note_failure(self, name: str, what: str) -> None:
        count = self._failures.get(name, 0) + 1
        self._failures[name] = count
        # Say it at first, then only now and then, so the log does not fill up.
        if count <= limits.UNHEALTHY_AFTER_FAILURES or count % limits.REPEAT_FAILURE_LOG_EVERY == 0:
            logging.error("%s failed (%d in a row): %s", name, count, what)

    def flush(self) -> bool:
        """Ask for a pass now and give it a moment, so mail has usually gone by the reply.

        False if it had not finished in time. The mail is still queued and will go.
        """
        with self._done:
            target = self._started_passes + 1
            self._wake.set()
            return self._done.wait_for(lambda: self._finished_passes >= target,
                                       limits.MAIL_WAIT_SECONDS)

    def stop(self) -> None:
        """Finish the current pass, waiting a limited time for it."""
        self._stopping.set()
        self._wake.set()
        if self.is_alive():
            self.join(limits.STOP_WAIT_SECONDS)
