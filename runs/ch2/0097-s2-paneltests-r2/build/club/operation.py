"""One unit of work: a request or a tick of the timer, inside one transaction.

Holds the time it happens at, and queues the email and history entries it produces.
"""
import json
from datetime import timedelta

from .clock import friendly, parse, reminder_time, stamp


# Mail about one member's booking: untrue, so not worth sending, once the booking is gone.
BOOKING_MAIL = ("signup", "waiting", "promoted", "offer", "free_place", "gone", "reminder",
                "guest", "moved", "dropout")


class Refused(Exception):
    def __init__(self, message, status=409):
        super().__init__(message)
        self.status = status


class Operation:
    def __init__(self, app):
        self.db, self.config, self.templates = app.db, app.config, app.templates
        self.now = app.clock.now()
        self.zone = self.config["zone"]
        self.notices = {}  # trip id -> lines for that trip's contacts

    # -- times
    def when(self, moment):
        return friendly(parse(moment) if isinstance(moment, str) else moment, self.zone)

    def started(self, trip):
        return self.now >= parse(trip["starts_at"])

    def late_from(self, trip):
        return parse(trip["starts_at"]) - timedelta(hours=self.config["late_window_hours"])

    def is_late(self, trip):
        return self.now >= self.late_from(trip)

    def reminder_due(self, trip):
        return self.now >= reminder_time(parse(trip["starts_at"]), self.zone,
                                         self.config["reminder_days"], self.config["reminder_hour"])

    # -- who
    def member(self, member_id):
        return self.db.one("SELECT * FROM members WHERE id = ?", member_id)

    def club_address(self):
        if self.config["club_contact"]:
            return self.config["club_contact"]
        row = self.db.one("SELECT email FROM members WHERE organiser = 1 AND active = 1 "
                          "ORDER BY organiser_since, id LIMIT 1")
        return row["email"]

    def contacts(self, trip_id):
        return self.db.all(
            "SELECT members.* FROM trip_contacts JOIN members ON members.id = member_id "
            "WHERE trip_id = ? AND organiser = 1 AND active = 1 ORDER BY members.id", trip_id)

    # -- mail
    def send(self, template, member, trip=None, to=None, expires_at=None, **values):
        """Queue an email to a member (or, with member None, to the address `to`)."""
        reply_to = [c["email"] for c in self.contacts(trip["id"])] if trip else []
        reply_to = reply_to or [self.club_address()]
        values = {"name": member["name"] if member else "", "reply_to": ", ".join(reply_to),
                  **({"trip": trip["title"], "when": self.when(trip["starts_at"])} if trip else {}),
                  **values}
        kind, subject, body = self.templates.render(template, values)
        self.db.run(
            "INSERT INTO mail (member_id, to_address, subject, body, kind, reply_to, trip_id, "
            "created_at, expires_at, last_attempt_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            member["id"] if member else None, member["email"] if member else to, subject, body,
            kind, json.dumps(reply_to), trip["id"] if trip else None, stamp(self.now),
            expires_at, stamp(self.now))

    def withdraw(self, member_id=None, trip_id=None, kinds=None):
        """Drop unsent mail that is no longer true. What we gave up on stays on the record."""
        clauses, args = ["gave_up = 0"], []
        if member_id is not None:
            clauses.append("member_id = ?")
            args.append(member_id)
        if trip_id is not None:
            clauses.append("trip_id = ?")
            args.append(trip_id)
        if kinds:
            clauses.append(f"kind IN ({', '.join('?' * len(kinds))})")
            args.extend(kinds)
        assert args
        self.db.run("DELETE FROM mail WHERE " + " AND ".join(clauses), *args)

    def notify_contacts(self, trip_id, line):
        self.notices.setdefault(trip_id, []).append(line)

    def flush_notices(self):
        for trip_id, lines in self.notices.items():
            trip = self.db.one("SELECT * FROM trips WHERE id = ?", trip_id)
            for contact in self.contacts(trip_id):
                self.send("contact_notice", contact, trip, details="\n".join(lines))
        self.notices = {}

    # -- history
    def record(self, actor, action, trip_id=None, member_id=None, detail=""):
        self.db.run("INSERT INTO log (at, actor_id, action, trip_id, member_id, detail) "
                    "VALUES (?, ?, ?, ?, ?, ?)", stamp(self.now),
                    actor["id"] if actor else None, action, trip_id, member_id, detail)


