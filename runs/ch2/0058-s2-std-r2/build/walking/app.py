"""Wires the service together and runs it with its scheduler."""

import logging
import sqlite3
import threading

from walking.accounts import Accounts
from walking.api import Api, Server
from walking.clock import Clock, ClockError
from walking.config import Settings
from walking.outbox import Outbox
from walking.store import Store
from walking.trips import Trips

_log = logging.getLogger("walking")

_TICK_SECONDS = 0.25
_MOST_FAILED_TICKS = 240
"""About a minute of failures in a row before the server gives up."""


class Service:
    """The HTTP server and the thread that does timed work."""

    def __init__(self, settings: Settings) -> None:
        """Raises OSError (folder or port) or sqlite3.Error (database)."""
        store = Store(settings.data_dir)
        clock = Clock(settings.data_dir)
        accounts = Accounts(store, clock, settings.config)
        accounts.ensure_first_organiser(settings.organiser_email)
        self._trips = Trips(store, clock, settings.config)
        self._outbox = Outbox(settings.data_dir, store)
        self.server = Server(settings.port, Api(accounts, self._trips), self._outbox)
        self._stopping = threading.Event()
        self._gave_up = False
        self._scheduler = threading.Thread(target=self._schedule, name="scheduler")

    def _schedule(self) -> None:
        failures = 0
        while not self._stopping.wait(_TICK_SECONDS):
            try:
                self._trips.run_due_work()
                self._outbox.deliver()
            except (sqlite3.Error, ClockError, OSError):
                # Nothing is marked done unless it was saved, so the next tick retries.
                failures += 1
                if failures == 1:
                    _log.exception("timed work failed; retrying")
                if failures >= _MOST_FAILED_TICKS:
                    _log.critical("timed work keeps failing; stopping the server")
                    self._gave_up = True
                    self.server.shutdown()
                    return
            else:
                failures = 0

    def run(self) -> bool:
        """Serve until `stop` is called. Returns False if timed work kept failing."""
        self._scheduler.start()
        try:
            self.server.serve_forever(poll_interval=0.1)
        finally:
            self._stopping.set()
            self._scheduler.join()
            self.server.server_close()
        return not self._gave_up

    def stop(self) -> None:
        """Ask `run` to return. Call from a thread other than the one in `run`."""
        self.server.shutdown()
