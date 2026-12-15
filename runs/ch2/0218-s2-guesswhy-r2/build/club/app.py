"""The shared context every module works through: store, clock, config, mailer, log, audit."""
import sys
from datetime import datetime

from .clock import format_time
from .config import Config
from .mailer import Mailer, make_sender
from .store import Store


class App:
    def __init__(self, data_dir, first_organiser_email, mail_sender="outbox"):
        self.data_dir = data_dir
        self.first_organiser_email = first_organiser_email
        from .clock import Clock
        self.clock = Clock(data_dir)
        self.config = Config(data_dir, first_organiser_email, self.log)
        self.store = Store(data_dir)
        self.mailer = Mailer(self, make_sender(mail_sender, data_dir))

    # -- helpers used everywhere -------------------------------------------------------------

    def log(self, message):
        """Operational output for whoever runs the server (not the audit trail)."""
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print("%s %s" % (stamp, message), file=sys.stdout, flush=True)

    def audit(self, actor, action, trip_id=None, member_id=None, detail=""):
        """Append to the trail organisers read at GET /log. Call inside a transaction."""
        state = self.store.data
        state["log"].append({
            "id": self.store.next_id("log"), "at": format_time(self.clock.now()),
            "actor_id": actor["id"] if actor else None,
            "actor_name": actor["name"] if actor else "system",
            "action": action, "trip_id": trip_id, "member_id": member_id, "detail": detail,
        })

    def local_time_text(self, iso_time):
        """A trip time in the club's time zone, 24-hour, e.g. "Saturday 01 May 2027 at 09:00"."""
        from .clock import parse_time
        local = parse_time(iso_time).astimezone(self.config.zone())
        return local.strftime("%A %d %B %Y at %H:%M")

    def member(self, member_id):
        return self.store.data["members"].get(str(member_id))

    def trip_reply_to(self, trip):
        contacts = [self.member(i) for i in trip["contacts"]]
        addresses = [m["email"] for m in contacts if m and m["active"]]
        return addresses or [self.config.get("club_contact")]

    # -- the periodic work (also run after every request) ------------------------------------

    def tick(self):
        """Send due reminders and (re)try mail. Cheap when there is nothing to do."""
        from . import reminders
        with self.store.lock:
            if not (reminders.has_due(self) or self.mailer.has_due()):
                return
            with self.store.transaction():
                reminders.queue_due(self)
                self.mailer.deliver_due()
