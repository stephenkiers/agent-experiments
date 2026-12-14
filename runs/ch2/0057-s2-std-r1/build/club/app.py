"""Puts the service together and runs it."""

import logging
import os
import sqlite3
import sys
import threading
from collections.abc import Mapping

from club import accounts, config, timed
from club.clock import Clock
from club.context import Context
from club.errors import ClockError, ConfigError, StoredDataError
from club.http_server import ClubServer
from club.mail import Writer
from club.outbox import Outbox
from club.store import Database

TICK_SECONDS = 0.5
MAX_FAILED_TICKS = 20

log = logging.getLogger("club")


def build(environment: Mapping[str, str]) -> Context:
    """Load settings, prepare DATA_DIR and make sure there is an organiser.

    Raises ConfigError, ClockError, StoredDataError, OSError or sqlite3.Error.
    """
    settings = config.load(environment)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    database = Database(settings.data_dir / "club.db")
    context = Context(
        config=settings,
        clock=Clock(settings.data_dir),
        database=database,
        outbox=Outbox(database, settings.data_dir),
        writer=Writer(settings.timezone),
    )
    accounts.ensure_first_organiser(context)
    return context


def run_timer(context: Context, stop: threading.Event) -> bool:
    """Do timed work until ``stop`` is set, then return True.

    A failed round is tried again. After MAX_FAILED_TICKS failures in a row
    (about ten seconds) return False: the service cannot do its job.
    """
    failures = 0
    while not stop.wait(TICK_SECONDS):
        try:
            timed.run(context)
        except (ClockError, StoredDataError, OSError, sqlite3.Error):
            failures += 1
            log.exception("timed work failed (%d of %d)", failures, MAX_FAILED_TICKS)
            if failures >= MAX_FAILED_TICKS:
                return False
        else:
            failures = 0
    return True


def main() -> int:
    """Serve until interrupted. Returns the process exit code."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        context = build(os.environ)
        server = ClubServer(context.config.port, context)
    except (ConfigError, ClockError, StoredDataError, OSError, sqlite3.Error) as error:
        print(f"cannot start: {error}", file=sys.stderr)
        return 1
    stop = threading.Event()
    healthy: list[bool] = []

    def timer() -> None:
        healthy.append(run_timer(context, stop))
        server.shutdown()

    thread = threading.Thread(target=timer, name="timer")
    with server:
        thread.start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            log.info("stopping")
        finally:
            stop.set()
            thread.join()
    return 0 if healthy == [True] else 1
