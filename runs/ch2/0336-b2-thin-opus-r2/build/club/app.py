"""Wiring: build the service from the environment and run its scheduler."""

import os
import threading
import traceback

from .config import load_config
from .service import Club
from .store import Store
from .timeutil import Clock

SCHEDULER_INTERVAL = 0.25  # seconds; timed work must happen within 2 s


def build_club(environ=os.environ):
    data_dir = os.path.abspath(environ.get("DATA_DIR", "data"))
    os.makedirs(data_dir, exist_ok=True)
    club = Club(Store(data_dir), load_config(data_dir, environ), Clock(data_dir))
    club.bootstrap_organiser(environ.get("ORGANISER_EMAIL"))
    return club


def start_scheduler(club):
    """Run reminders and alerts in the background. Returns a stop event."""
    stop = threading.Event()

    def loop():
        while not stop.wait(SCHEDULER_INTERVAL):
            try:
                club.run_due_work()
            except Exception:
                traceback.print_exc()

    threading.Thread(target=loop, name="scheduler", daemon=True).start()
    return stop
