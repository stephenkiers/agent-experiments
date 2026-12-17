"""Puts the pieces together.

``App`` owns one of each shared part, and every request handler and timed
job reaches them through it:

    app.settings   environment settings; app.config is the club's config.json rules
    app.clock      the current time (honours DATA_DIR/now.txt)
    app.store      crash-safe data, see store.py
    app.mailer     outgoing email, see mail.py
    app.auth       who is calling, see auth.py
    app.runner     timed jobs and periodic tasks, see runner.py
    app.router     the endpoints
    app.member_hooks  what other features do when a member is switched off
                   or demoted, see members.py
    app.trip_hooks what other features do when a trip's time, places or
                   cancellation changes, see trips.py
    app.booking_hooks what other features do when someone gets a place,
                   see bookings.py
    app.startup    functions ``fn(app)`` run once the data is ready, before
                   the server starts listening (reminders.py plans its jobs)

To add endpoints, write a module with ``register(router)`` and list it in
``ROUTE_MODULES``.  To add timed work, call ``app.runner.on(...)`` from a
module's ``setup(app)`` and list it in ``SETUP_MODULES``.

Start-up order: load the data (filling an empty server from ``IMPORT_FILE``
if one is given), create the first organiser on a brand-new server, then run
``app.startup``.
"""

import logging
import os
import signal
import time

from . import (actionlog, api_bookings, api_log, api_login, api_members, api_system,
               api_transfer, api_trips, auth, bookings, members, reminders, transfer, trips)
from .auth import Authenticator
from .clock import Clock
from .mail import Mailer, make_sender
from .runner import Runner
from .settings import SettingsError
from .store import Store
from .templates import Templates
from .web import Router, make_server

log = logging.getLogger(__name__)

HOST = "127.0.0.1"
REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES_DIR = os.path.join(REPO_DIR, "templates")

ROUTE_MODULES = [api_system, api_login, api_members, api_trips, api_bookings, api_log,
                 api_transfer]
SETUP_MODULES = [api_trips, api_bookings, reminders]

TIDY_EVERY_SECONDS = 3600


class App:
    def __init__(self, settings, templates_dir=TEMPLATES_DIR):
        self.settings = settings
        self.config = settings.config
        os.makedirs(settings.data_dir, exist_ok=True)
        self.clock = Clock(settings.data_dir, self.config.zone)
        self.store = Store(settings.data_dir)
        self.templates = Templates(templates_dir)
        self.mailer = Mailer(self.store, self.clock, self.templates,
                             make_sender(settings.mail_sender, settings.data_dir),
                             self.config, settings.organiser_email)
        self.auth = Authenticator(settings.auth, self.clock)
        self.runner = Runner(self.store, self.clock)
        self.router = Router()
        self.member_hooks = members.Hooks()
        self.trip_hooks = trips.Hooks()
        self.booking_hooks = bookings.Hooks()
        self.startup = []
        for module in ROUTE_MODULES:
            module.register(self.router)
        for module in SETUP_MODULES:
            module.setup(self)
        self.runner.every_tick(lambda now: self.mailer.flush())
        self._last_tidy = None
        self.runner.every_tick(self._tidy)
        self._import()
        self._bootstrap()
        for task in self.startup:
            task(self)

    def _import(self):
        """Fill an empty server from IMPORT_FILE.  Data already there is never overwritten."""
        path = self.settings.import_file
        if not path:
            return
        with self.store.transaction() as state:
            if not transfer.is_empty(state):
                log.info("IMPORT_FILE is set but this server already has data, so it is ignored.")
                return
            counts = transfer.load(state, transfer.read_file(path))
        log.info("Imported %s: %s members, %s trips, %s log entries, %s failed emails.", path,
                 counts["members"], counts["trips"], counts["log"], counts["mail_failures"])

    def _bootstrap(self):
        """Create the first organiser on a brand-new server."""
        with self.store.transaction() as state:
            if state["members"]:
                return
            if not self.settings.organiser_email:
                raise SettingsError(["ORGANISER_EMAIL must be set the first time the server "
                                     "starts, to name the club's first organiser"])
            now = self.clock.now()
            first = members.seed_first_organiser(state, self.settings.organiser_email, now)
            actionlog.record(state, now, actionlog.MEMBER_ADDED, member=first["id"])
            log.info("First start: %s is the first organiser.", self.settings.organiser_email)

    def _tidy(self, now):
        if self._last_tidy is not None and time.monotonic() - self._last_tidy < TIDY_EVERY_SECONDS:
            return
        self._last_tidy = time.monotonic()
        with self.store.transaction() as state:
            auth.tidy(state, now)

    def listen(self):
        """Bind the port.  Raises OSError if it is taken."""
        return make_server(self, HOST, self.settings.port)

    def serve(self, server):
        """Run until stopped by Ctrl-C or SIGTERM."""
        signal.signal(signal.SIGTERM, _stop_on_signal)
        self.runner.start()
        log.info("Listening on http://%s:%s with data in %s", HOST, self.settings.port,
                 self.settings.data_dir)
        try:
            server.serve_forever(poll_interval=0.25)
        except KeyboardInterrupt:
            log.info("Stopping.")
        finally:
            self.runner.stop()
            server.server_close()


def _stop_on_signal(signum, frame):
    raise KeyboardInterrupt
