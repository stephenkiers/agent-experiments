"""Puts the parts together and runs the timed work."""
from __future__ import annotations

import contextlib
import datetime as dt
import logging
import os
import sqlite3
import threading
from collections.abc import Callable, Iterator

from . import members, notices, reminders
from .clock import Clock
from .config import ConfigFile
from .context import Context
from .db import Database
from .errors import ClockError, ConfigError
from .limits import (
    KEEP_FAILED_MAIL,
    KEEP_LOG,
    KEEP_REMINDER_MARKS,
    KEEP_SENT_MAIL,
    PRUNE_EVERY,
    THREAD_STOP_SECONDS,
    TICK_SECONDS,
)
from .mail import Postman, make_sender
from .store import Store

log = logging.getLogger(__name__)

# Trouble outside our control that the next tick may well not meet again.
PASSING_ERRORS = (sqlite3.Error, OSError, ClockError, ConfigError)

_CONFIG_ALERT = "config_alert"


class App:
    def __init__(self, data_dir: str, organiser_email: str,
                 mail_sender: str = "outbox") -> None:
        """Open the club's data. `organiser_email` must be a checked address.

        Raises OSError, sqlite3.Error, ValueError, ImportError, AttributeError,
        ClockError or ConfigError if the service cannot start.
        """
        os.makedirs(data_dir, exist_ok=True)
        self.clock = Clock(data_dir)
        self.config = ConfigFile(data_dir)
        self.config.create_if_missing()
        self.config.load()  # fail now, not later, if there are no usable settings
        sender = make_sender(mail_sender, data_dir)
        self.db = Database(data_dir)
        self.postman = Postman(self.transaction, sender)
        self.failed: str | None = None  # set if timed work has stopped
        self._pruned_at: dt.datetime | None = None
        self._stop = threading.Event()
        self._wake_postman = threading.Event()
        self._ticked = threading.Condition()
        self._ticks = 0
        self._threads: list[threading.Thread] = []
        with self.transaction() as ctx:
            members.ensure_recovery_organiser(ctx, organiser_email)

    @contextlib.contextmanager
    def transaction(self) -> Iterator[Context]:
        with self.db.transaction() as conn:
            yield Context(Store(conn), self.clock.now(), self.config.load())

    def send_soon(self) -> None:
        """Call after a change has committed, to get its mail on the way."""
        if self.postman.sender.immediate:
            self.postman.deliver_due()
        else:
            self._wake_postman.set()

    def tick(self) -> None:
        """Do the timed work that is due now, apart from sending mail."""
        with self.transaction() as ctx:
            self._report_config_problem(ctx)
            reminders.queue_due(ctx)
            if self._pruned_at is None or abs(ctx.now - self._pruned_at) >= PRUNE_EVERY:
                ctx.store.prune(ctx.now, KEEP_SENT_MAIL, KEEP_FAILED_MAIL, KEEP_LOG,
                                KEEP_REMINDER_MARKS)
                self._pruned_at = ctx.now

    def _report_config_problem(self, ctx: Context) -> None:
        """Email organisers once about each new mistake in config.json."""
        problem = self.config.problem or ""
        if problem == (ctx.store.meta(_CONFIG_ALERT) or ""):
            return
        if problem:
            notices.alert_organisers(
                ctx, "The settings file has a mistake, so your latest changes are NOT in "
                f"use. The last good settings still apply.\n\n{problem}")
        ctx.store.set_meta(_CONFIG_ALERT, problem)

    def wait_for_tick(self, timeout: float) -> bool:
        """Wait for a whole timer pass that begins after this call."""
        with self._ticked:
            target = self._ticks + 2
            return self._ticked.wait_for(lambda: self._ticks >= target, timeout)

    def _count_tick(self) -> None:
        with self._ticked:
            self._ticks += 1
            self._ticked.notify_all()

    def start_timers(self) -> None:
        # Separate threads, so a slow mail service cannot hold up reminders.
        loops = (("reminders", self._reminder_loop), ("mail", self._mail_loop))
        for name, loop in loops:
            thread = threading.Thread(target=self._watch, args=(name, loop), daemon=True)
            thread.start()
            self._threads.append(thread)

    def _watch(self, name: str, loop: Callable[[], None]) -> None:
        """Make a timer thread's death visible: /health then reports it."""
        try:
            loop()
        except BaseException:
            self.failed = f"the {name} timer has stopped; restart the server"
            log.critical(self.failed)
            raise

    def _reminder_loop(self) -> None:
        last_problem = ""
        while not self._stop.is_set():
            try:
                self.tick()
            except PASSING_ERRORS as error:
                problem = f"{type(error).__name__}: {error}"
                if problem != last_problem:  # say it once, not four times a second
                    log.exception("reminder timer failed; will keep trying")
                    last_problem = problem
            else:
                last_problem = ""
                self._count_tick()
            self._stop.wait(TICK_SECONDS)

    def _mail_loop(self) -> None:
        last_problem = ""
        while not self._stop.is_set():
            try:
                self.postman.deliver_due()
                last_problem = ""
            except PASSING_ERRORS as error:
                problem = f"{type(error).__name__}: {error}"
                if problem != last_problem:
                    log.exception("mail timer failed; will keep trying")
                    last_problem = problem
            self._wake_postman.wait(TICK_SECONDS)
            self._wake_postman.clear()

    def stop(self) -> None:
        self._stop.set()
        self._wake_postman.set()
        for thread in self._threads:
            thread.join(THREAD_STOP_SECONDS)
        if not any(thread.is_alive() for thread in self._threads):
            self.db.close()
