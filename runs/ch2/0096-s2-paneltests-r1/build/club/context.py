"""What one piece of work needs: the data, the settings, the time, and ways to tell people."""

import json
import logging

from . import clock, wording
from .errors import Refused

log = logging.getLogger("club")


def display_name(member):
    return member["name"] or member["email"]


def short_name(member):
    """'Mary O.', as other members see each other."""
    words = member["name"].split()
    if not words:
        return member["email"]
    return words[0] if len(words) == 1 else f"{words[0]} {words[-1][0].upper()}."


class Context:
    def __init__(self, db, config, now, actor=None):
        self.db, self.config, self.now, self.actor = db, config, now, actor

    # -- reading ---------------------------------------------------------
    def member(self, member_id):
        row = self.db.one("SELECT * FROM members WHERE id = ?", member_id)
        if not row:
            raise Refused("There is no such member.", 404)
        return row

    def trip(self, trip_id):
        row = self.db.one("SELECT * FROM trips WHERE id = ?", trip_id)
        if not row:
            raise Refused("There is no such trip.", 404)
        return row

    def contacts(self, trip_id):
        return self.db.all(
            "SELECT m.* FROM trip_contacts c JOIN members m ON m.id = c.member_id "
            "WHERE c.trip_id = ? AND m.active = 1 AND m.organiser = 1 ORDER BY m.id", trip_id)

    def in_late_window(self, trip):
        return self.now >= trip["starts_at"] - self.config["late_window_hours"] * 3600

    def spoken(self, seconds):
        return clock.spoken(seconds, self.config["zone"])

    # -- writing ---------------------------------------------------------
    def record(self, action, member_id=None, trip_id=None, automatic=False, **detail):
        actor_id = None if automatic or not self.actor else self.actor["id"]
        self.db.run("INSERT INTO history (at, actor_id, action, member_id, trip_id, detail) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    self.now, actor_id, action, member_id, trip_id, json.dumps(detail))

    def reply_to(self, trip_id=None):
        """The trip's contacts, or failing them the club's own address."""
        people = [m["email"] for m in self.contacts(trip_id)] if trip_id else []
        if not people and self.config["club_contact"]:
            people = [self.config["club_contact"]]
        if not people:
            log.warning("No reply address: fill in club_contact in config.json and restart.")
        return people

    def queue(self, kind, address, subject, body, member_id=None, trip=None, token_hash=None):
        trip_id = trip["id"] if trip else None
        self.db.run(
            "INSERT INTO mail (kind, member_id, address, trip_id, trip_starts_at, token_hash, "
            "subject, body, reply_to, queued_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            kind, member_id, address, trip_id, trip["starts_at"] if trip else None, token_hash,
            subject, body, json.dumps(self.reply_to(trip_id)), self.now)

    def mail_member(self, kind, member_id, trip, phrases=(), changes=()):
        """One email to one member about one trip."""
        member = self.member(member_id)
        if not member["active"]:
            return
        subject, body = wording.render(
            kind, name=display_name(member), trip=trip["title"],
            when=self.spoken(trip["starts_at"]), details=trip["description"],
            note="\n\n".join(phrases), changes="\n".join(changes))
        self.queue(kind, member["email"], subject, body, member_id=member_id, trip=trip)
