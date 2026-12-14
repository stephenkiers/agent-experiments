"""Putting the parts together: start-up, and running one piece of work safely."""

import logging
import os
import threading

from . import auth, clock, config, mail, people, places, postbox, store, transfer
from .errors import StartupError

TICK_SECONDS = 0.25
MAIL_WAIT_SECONDS = 5


class App:
    def __init__(self, env, root):
        """`env` is the process environment; `root` is the folder holding templates/."""
        data_dir = env.get("DATA_DIR")
        if not data_dir:
            raise StartupError("Set DATA_DIR to the folder the data should be kept in.")
        organiser = env.get("ORGANISER_EMAIL", "").strip()
        try:
            os.makedirs(data_dir, exist_ok=True)
        except OSError as error:
            raise StartupError(f"Cannot create the data folder: {error}")

        self.config = config.load(data_dir)
        self.clock = clock.Clock(data_dir)
        self.auth = auth.choose(env.get("AUTH", ""))
        templates = mail.Templates(os.path.join(root, "templates"))
        send = mail.load_sender(env.get("MAIL_SENDER", ""), data_dir)

        self.store = store.Store(data_dir)
        self._open_data(env.get("IMPORT_FILE", ""), organiser)
        with self.store.transaction() as state:
            fallback = organiser or people.active_organisers(state)[0]["email"]
        self.postbox = postbox.Postbox(self.config, templates, fallback)
        self.mailer = mail.Mailer(self.store, self.clock, send)
        self._stopping = threading.Event()

    def _open_data(self, import_file, organiser):
        if self.store.exists():
            self.store.load()
            if import_file:
                logging.warning("IMPORT_FILE ignored: this data folder already has data.")
        else:
            state = transfer.read(import_file) if import_file else store.empty_state()
            self._ensure_organiser(state, organiser)
            self.store.create(state)
        with self.store.transaction() as state:
            if not people.active_organisers(state):
                raise StartupError("There is no organiser. Set ORGANISER_EMAIL.")

    @staticmethod
    def _ensure_organiser(state, email):
        """The club's first organiser exists from the very first start."""
        if not email:
            return
        member = people.by_email(state, email)
        if member is None:
            # "jo.bloggs@..." becomes "Jo Bloggs"; it is used to sign trip mail.
            words = email.split("@")[0].replace(".", " ").replace("_", " ").split()
            name = " ".join(w.capitalize() for w in words) or "Organiser"
            people.add_record(state, email, name, "", True)
        elif not people.active_organisers(state):
            member.update(organiser=True, active=True)

    def run(self, work):
        """Run work(state, now) as one saved change, with the trips up to date.

        Returns what `work` returns, after any mail it caused has been sent.
        """
        with self.store.transaction() as state:
            first_new = state["next_mail_id"]
            now = self.clock.now()
            self._settle(state, now)
            result = work(state, now)
            self._settle(state, now)
            last_new = state["next_mail_id"] - 1
        if last_new >= first_new:
            self.mailer.wait_for(last_new, MAIL_WAIT_SECONDS)
        return result

    def _settle(self, state, now):
        for trip in state["trips"].values():
            places.settle(state, trip, now, self.postbox)

    def tick(self):
        """Timed work: reminders, offers running out and alerts."""
        with self.store.transaction() as state:
            self._settle(state, self.clock.now())
        self.mailer.wake()

    def start(self):
        """Start the background threads."""
        self.mailer.start()
        threading.Thread(target=self._keep_ticking, name="timer", daemon=True).start()

    def _keep_ticking(self):
        while not self._stopping.wait(TICK_SECONDS):
            try:
                self.tick()
            except Exception:
                logging.exception("Timed work failed; trying again shortly")

    def stop(self):
        self._stopping.set()
