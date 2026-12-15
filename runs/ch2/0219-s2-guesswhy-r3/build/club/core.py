"""The Club object: settings, clock, saved data and mailer, shared by every part of the service."""
import logging
import os
import threading

from . import config as config_module
from .clock import Clock, format_time, parse_time
from .errors import not_found
from .mail import Mailer, make_sender
from .store import Store

log = logging.getLogger("club")


def normalise_email(email):
    """Addresses are compared ignoring case and spaces."""
    return "".join(email.split()).lower()


class Club:
    def __init__(self, data_dir, organiser_email, templates_dir, mail_sender=None):
        os.makedirs(data_dir, exist_ok=True)
        self.data_dir = data_dir
        self.config = config_module.load(data_dir, organiser_email)
        self.clock = Clock(data_dir)
        self.store = Store(data_dir)
        self.mailer = Mailer(self, templates_dir, make_sender(mail_sender, data_dir))
        self.lock = threading.RLock()  # one request or scheduler tick at a time
        self.dirty = False

    @property
    def data(self):
        return self.store.data

    def now(self):
        return self.clock.now()

    def mark(self):
        self.dirty = True

    def commit(self):
        """Save to disk (before any reply), then deliver the emails the change produced."""
        if self.dirty:
            self.store.save()
            self.dirty = False
        if self.mailer.deliver():
            self.store.save()

    def rollback(self):
        self.store.reload()
        self.dirty = False

    # -- lookups -------------------------------------------------------------------------

    def member(self, member_id):
        member = self.data["members"].get(str(member_id))
        if member is None:
            raise not_found("No such member.")
        return member

    def find_member_by_email(self, email):
        key = normalise_email(email)
        for member in self.data["members"].values():
            if normalise_email(member["email"]) == key:
                return member
        return None

    def trip(self, trip_id):
        trip = self.data["trips"].get(str(trip_id))
        if trip is None:
            raise not_found("No such trip.")
        return trip

    def active_organisers(self):
        return [m for m in self.data["members"].values() if m["active"] and m["organiser"]]

    # -- audit log -----------------------------------------------------------------------

    def audit(self, actor, action, trip_id=None, member_id=None, **detail):
        """Record who did what and when. `actor` is a member dict or None for the system."""
        self.data["log"].append({
            "id": self.store.next_id("log"),
            "at": format_time(self.now()),
            "actor": actor["id"] if actor else "system",
            "action": action,
            "trip_id": trip_id,
            "member_id": member_id,
            "detail": detail,
        })
        self.mark()

    # -- email helpers -------------------------------------------------------------------

    def when(self, trip_or_moment):
        """A time in club time, 24-hour, as used in every email."""
        moment = trip_or_moment
        if isinstance(trip_or_moment, dict):
            moment = parse_time(trip_or_moment["starts_at"])
        return moment.astimezone(self.config.zone).strftime("%A %d %B %Y at %H:%M")

    def reply_to(self, trip):
        """The trip's contacts, or the club contact if none are left."""
        addresses = [self.data["members"][str(i)]["email"] for i in trip["contacts"]
                     if self.data["members"][str(i)]["active"]]
        return addresses or ([self.config.club_contact] if self.config.club_contact else [])

    def mail_member(self, kind, member, trip=None, **values):
        """Queue a mail to one member; trip mail replies go to the trip's contacts."""
        if not member["active"]:
            return
        values.setdefault("name", member["name"])
        values.setdefault("guest_line", "")
        values.setdefault("note", "")
        reply_to = None
        if trip is not None:
            values.update(title=trip["title"], when=self.when(trip), trip_id=trip["id"])
            reply_to = self.reply_to(trip)
        self.mailer.queue(kind, member["email"], values, reply_to)
