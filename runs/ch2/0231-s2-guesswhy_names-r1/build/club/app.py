"""Wires the services together, starts up, and runs the timed work."""

import logging
import threading

from .auth import AuthService
from .clock import Clock
from .config import load_config
from .context import Context
from .mail import Mailer, load_sender
from .members import MemberService
from .store import Store
from .trips import TripService

log = logging.getLogger("club")
TICK_SECONDS = 0.25


class App:
    def __init__(self, data_dir, templates_dir, organiser_email, mail_sender):
        data_dir.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(filename=data_dir / "server.log", level=logging.INFO,
                            format="%(asctime)s %(levelname)s %(message)s")
        self.store = Store(data_dir)
        if self.store.fresh and not organiser_email:
            raise SystemExit("ORGANISER_EMAIL must be set the first time the server starts.")
        self.config = load_config(data_dir, organiser_email)
        self.clock = Clock(data_dir)
        self.mailer = Mailer(load_sender(data_dir, mail_sender), templates_dir, self.clock, self.config, self.store)
        self.ctx = Context(self.store, self.config, self.clock, self.mailer)
        self.auth = AuthService(self.ctx)
        self.trips = TripService(self.ctx)
        self.members = MemberService(self.ctx, self.auth, self.trips)
        if self.store.fresh:
            self._seed_organiser(organiser_email.strip())

    def _seed_organiser(self, email):
        member_id = self.store.next_id("member")
        self.store.data["members"][str(member_id)] = {
            "id": member_id, "email": email, "name": email.split("@")[0], "phone": "",
            "organiser": True, "active": True,
        }
        self.store.fresh = False
        self.store.save()

    def after_change(self):
        """Run inside every writing request: reminders now due, then deliver mail."""
        self.trips.sweep_reminders()
        self.mailer.deliver_due()

    def log_entries(self, query):
        wanted = {}
        for field in ("trip_id", "member_id"):
            if query.get(field):
                try:
                    wanted[field] = int(query[field][0])
                except ValueError:
                    wanted[field] = None
        entries = self.store.data["log"]
        if "trip_id" in wanted:
            entries = [e for e in entries if e["trip_id"] == wanted["trip_id"]]
        if "member_id" in wanted:
            member = self.store.data["members"].get(str(wanted["member_id"]))
            entries = [e for e in entries if member and e["member"] == member["email"]]
        return entries

    def run_timed_work(self, stop):
        """Reminders, mail retries and tidying: every tick, with no request needed."""
        ticks = 0
        stop_event = stop
        while not stop_event.wait(TICK_SECONDS):
            try:
                ticks += 1
                with self.store.transaction(write=False):
                    changed = self.trips.sweep_reminders()
                    changed = self.mailer.deliver_due() or changed
                    if ticks % 240 == 0:
                        changed = self.auth.purge_expired() or changed
                    if changed:
                        self.store.save()
            except Exception:
                log.exception("timed work failed")

    def start_timed_work(self):
        stop = threading.Event()
        threading.Thread(target=self.run_timed_work, args=(stop,), daemon=True).start()
        return stop
