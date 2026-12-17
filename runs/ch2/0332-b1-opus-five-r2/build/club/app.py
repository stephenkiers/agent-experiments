"""Wiring: builds every shared service once and hands it to the features.

``App`` holds the settings, clock, store, mailer, job runner, router and
event hooks (see events.py). Each
feature module in ``club/features`` has a ``setup(app)`` function that adds its
endpoints to ``app.router`` and its job handlers to ``app.runner``; list new
modules in ``club/features/__init__.py``. A feature that must check the saved
data once at start-up (after any import) registers ``fn(state, now)`` with
``app.at_start``; it runs inside a transaction.
"""

import logging
from datetime import timedelta

from . import actionlog, members, transfer
from .clock import Clock, ClubTime
from .config import ConfigError, load_mail_sender
from .events import Events
# Imported before any Store is built: feature modules (and the record modules
# they import, such as trips.py) declare their saved sections at import time,
# and the store fills in missing sections only when it loads.
from .features import FEATURES
from .http import Router
from .jobs import Runner
from .mail import Mailer, OutboxSender, Templates
from .store import Store

log = logging.getLogger(__name__)


class App:
    def __init__(self, settings):
        self.settings = settings
        # Before a trip, freed places are offered rather than handed out (Q3).
        self.late_window = timedelta(hours=settings.late_window_hours)
        self.clock = Clock(settings.data_dir)
        self.club_time = ClubTime(settings.timezone)
        self.store = Store(settings.data_dir)  # creates DATA_DIR if missing
        self.templates = Templates(settings.template_dir)
        if settings.mail_sender:
            sender = load_mail_sender(settings.mail_sender)
        else:
            sender = OutboxSender(settings.data_dir)
        self.mailer = Mailer(
            self.store, self.clock, self.club_time, self.templates, sender, settings.mail_retry_hours
        )
        self.runner = Runner(self.store, self.clock)
        self.runner.every_tick(lambda now: self.mailer.flush())
        self.router = Router()
        self.events = Events()
        self._start_checks = []

        for feature in FEATURES:
            feature.setup(self)

    def at_start(self, fn):
        """Run ``fn(state, now)`` in a transaction once the data is ready at start-up."""
        self._start_checks.append(fn)

    def prepare_data(self):
        """Load ``IMPORT_FILE`` into an empty server, make sure the club has
        its first organiser, then run the features' start-up checks."""
        if self.settings.import_file:
            self._import(self.settings.import_file)
        self._ensure_first_organiser()
        if self._start_checks:
            now = self.clock.now()
            with self.store.transaction() as state:
                for check in self._start_checks:
                    check(state, now)

    def _import(self, path):
        """Fill an empty server from an export file (plan item 52). Sends no mail."""
        if not self.store.is_empty():
            log.info("IMPORT_FILE %s not loaded: %s already has data, and an import never overwrites it",
                     path, self.settings.data_dir)
            return
        try:
            data = transfer.read_file(path)
            with self.store.transaction() as state:
                counts = transfer.import_data(state, data)
        except transfer.ImportProblem as exc:
            raise ConfigError(f"environment variable IMPORT_FILE: cannot load {path}: {exc}") from None
        log.info("loaded %s: %d members, %d trips, %d log entries, %d failed emails",
                 path, counts["members"], counts["trips"], counts["log"], counts["mail_failures"])
        email = self.settings.organiser_email
        if email:
            with self.store.read() as state:
                member = members.find_by_email(state, email)
                if member is None or not (member["active"] and member["organiser"]):
                    log.warning("ORGANISER_EMAIL %s is not a current organiser in the imported data; "
                                "the imported organisers can add them", email)

    def _ensure_first_organiser(self):
        with self.store.read() as state:
            has_members = bool(state["members"])
        if has_members:
            return
        email = self.settings.organiser_email
        if not email:
            raise ConfigError("environment variable ORGANISER_EMAIL must be set on first start (there are no members yet)")
        now = self.clock.now()
        with self.store.transaction() as state:
            member = members.add_member(state, email, members.default_name_for(email), organiser=True, now=now)
            actionlog.record(state, now, actionlog.MEMBER_ADDED, by=None, member=member)
        log.info("created first organiser %s (member %d)", email, member["id"])

    def club_contact(self, state):
        """Where replies go when a trip has no contacts (plan item 48)."""
        if self.settings.club_contact:
            return self.settings.club_contact
        organisers = sorted(members.active_organisers(state), key=lambda m: m["id"])
        if organisers:
            return organisers[0]["email"]
        return self.settings.organiser_email
