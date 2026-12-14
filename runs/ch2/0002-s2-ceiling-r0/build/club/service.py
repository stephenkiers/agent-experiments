"""The things every part of the service needs, and who gets mail about what."""

import json
from dataclasses import dataclass

from . import clock as times
from .config import Config
from .db import Database
from .mail import Templates


@dataclass
class Service:
    config: Config
    db: Database
    clock: times.Clock
    templates: Templates
    organiser_email: str

    def when(self, seconds):
        return times.describe(seconds, self.config.zone)

    def iso(self, seconds):
        return times.iso(seconds, self.config.zone)

    @property
    def club_contact(self):
        return self.config.club_contact or self.organiser_email

    def trip_contacts(self, trip_id):
        return self.db.all(
            "SELECT m.* FROM contacts c JOIN members m ON m.id = c.member_id "
            "WHERE c.trip_id = ? AND m.active = 1 ORDER BY m.id", trip_id)

    def queue_mail(self, template, member, now, trip=None, **values):
        """Queue one message about `trip` (if any) to a member row or an address."""
        contacts = self.trip_contacts(trip["id"]) if trip else []
        reply_to = [c["email"] for c in contacts] or [self.club_contact]
        if isinstance(member, str):
            to, name = member, "organiser"
        else:
            to, name = member["email"], member["name"]
        fields = {
            "club_name": self.config.club_name,
            "name": name,
            "contacts": ", ".join(c["name"] for c in contacts) or "the club",
            **values,
        }
        if trip:
            fields["trip"] = trip["title"]
            fields["when"] = self.when(trip["starts_at"])
        message = self.templates.render(template, to, reply_to, fields)
        self.db.run("INSERT INTO mail (at, message, status) VALUES (?, ?, 'pending')",
                    now, json.dumps(message))

    def record(self, now, by, action, member=None, trip_id=None):
        """Add to the organisers' record of who did what."""
        self.db.run("INSERT INTO log (at, by_email, action, member_email, trip_id) "
                    "VALUES (?, ?, ?, ?, ?)",
                    now, by["email"], action, member["email"] if member else None, trip_id)
