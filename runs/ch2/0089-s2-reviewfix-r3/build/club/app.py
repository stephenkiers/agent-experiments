"""Puts the parts together and runs the timed work."""
import logging
import os
from contextlib import contextmanager
from datetime import timedelta
from typing import Dict, Iterator, List, Optional

from .background import EXPECTED_FAILURES, Worker
from .bookings import offer_to_held_newcomers
from .clock import Clock
from .delivery import Mailer
from .errors import StartupError
from .health import Health
from .limits import (HOUSEKEEPING_SECONDS, LOGIN_RATE_WINDOW_HOURS, POLL_SECONDS,
                     WORKER_STOP_SECONDS)
from .members import set_up_first_organiser
from .models import Member
from .reminders import queue_due_reminders
from .senders import load_sender
from .settings import Environment, SettingsSource
from .store import Store
from .unit import Unit

log = logging.getLogger(__name__)


class App:
    def __init__(self, environment: Environment) -> None:
        """Prepare the data folder. Raises StartupError, OSError or sqlite3.Error."""
        self.environment = environment
        try:
            os.makedirs(environment.data_dir, exist_ok=True)
        except OSError as error:
            raise StartupError(f"DATA_DIR cannot be created: {error}") from None
        self.clock = Clock(environment.data_dir)
        self.settings = SettingsSource(environment.data_dir)
        sender = load_sender(environment.mail_sender, environment.data_dir)
        self.store = Store(environment.data_dir)
        self.mailer = Mailer(self.transaction, sender)
        self.health = Health()
        self._workers: List[Worker] = []
        with self.transaction() as unit:
            set_up_first_organiser(unit)

    @contextmanager
    def transaction(self, actor: Optional[Member] = None) -> Iterator[Unit]:
        """One unit of work: committed on leaving, rolled back if it raises.

        Raises ClockError or sqlite3.Error.
        """
        settings = self.settings.current()
        with self.store.transaction() as repo:
            yield Unit(repo, settings, self.clock.now(), self.environment.organiser_email, actor)

    def run_timed_work(self) -> None:
        with self.transaction() as unit:
            queue_due_reminders(unit)
            offer_to_held_newcomers(unit)

    def prune(self) -> None:
        with self.transaction() as unit:
            unit.repo.prune(
                unit.now,
                login_requests_before=unit.now - timedelta(hours=LOGIN_RATE_WINDOW_HOURS),
                mail_before=unit.now - timedelta(days=unit.settings.mail_retention_days),
                log_before=unit.now - timedelta(days=unit.settings.log_retention_days))

    def after_change(self, request: str) -> None:
        """Do at once what a saved change has made due.

        The change is committed, so an expected failure here must not report it as failed;
        the background workers will try again.
        """
        try:
            self.run_timed_work()  # e.g. a place given after the reminder time
            self.mailer.after_change()
        except EXPECTED_FAILURES as error:
            log.error("%s: saved, but follow-up work failed", request)
            self.health.failed("after-request", error)
        else:
            self.health.succeeded("after-request")

    def start_background(self) -> None:
        self._workers = [
            Worker("timed-work", self.run_timed_work, POLL_SECONDS, self.health),
            Worker("mail", self.mailer.send_due, POLL_SECONDS, self.health, self.mailer.wake),
            Worker("housekeeping", self.prune, HOUSEKEEPING_SECONDS, self.health)]
        for worker in self._workers:
            worker.start()

    def stop(self) -> None:
        """Stop the workers and close the database."""
        for worker in self._workers:
            worker.stop()
        for worker in self._workers:
            worker.join(WORKER_STOP_SECONDS)
        self.store.close()

    def stopped_workers(self) -> List[str]:
        return [w.name for w in self._workers if not w.is_alive()]

    def degraded(self) -> List[str]:
        """What is not working as it should, by name. Does not touch the database."""
        config = ["config"] if self.settings.problem else []
        return config + self.health.failing() + self.stopped_workers()

    def status_report(self) -> Dict[str, object]:
        """For organisers, at GET /status."""
        return {"config": {"in_effect": self.settings.problem is None,
                           "error": self.settings.problem},
                "jobs": self.health.report(), "stopped": self.stopped_workers()}
