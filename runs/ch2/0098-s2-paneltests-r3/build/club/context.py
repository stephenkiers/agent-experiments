"""What one piece of work needs: the database, the settings and the time."""
import json
import os
from datetime import datetime, timedelta
from string import Template
from zoneinfo import ZoneInfo

from .errors import NotFound

TEMPLATES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")

# Templates that are a variant of another kind of mail.
VARIANT_OF = {
    "guest_added_waiting": "guest_added",
    "guest_removed_waiting": "guest_removed",
    "guest_removed_promoted": "guest_removed",
    "accepted_without_guest": "accepted",
    "place_open_without_guest": "place_open",
    "time_changed_offer": "time_changed",
}

FORMER = "Former member"

TEMPLATE_NAMES = [
    "login", "welcome", "confirmed", "waiting", "promoted", "offer", "offer_withdrawn",
    "place_open", "place_open_without_guest", "accepted", "accepted_without_guest",
    "guest_added", "guest_added_waiting", "guest_renamed", "guest_removed",
    "guest_removed_waiting", "guest_removed_promoted", "dropped_out", "reminder",
    "time_changed", "time_changed_offer", "cancelled", "contacts_alert", "partials/on_behalf",
]


def template(name):
    with open(os.path.join(TEMPLATES, name + ".txt"), encoding="utf-8") as handle:
        return handle.read()


class Context:
    def __init__(self, db, config, now):
        self.db = db
        self.config = config
        self.now = now
        self.zone = ZoneInfo(config["timezone"])

    # -- reading -----------------------------------------------------------
    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)

    def member(self, member_id):
        row = None
        if isinstance(member_id, int) and not isinstance(member_id, bool):
            row = self.one("SELECT * FROM members WHERE id = ?", member_id)
        if not row:
            raise NotFound("There is no such member.")
        return row

    def trip(self, trip_id):
        row = self.one("SELECT * FROM trips WHERE id = ?", trip_id)
        if not row:
            raise NotFound("There is no such trip.")
        return row

    # -- times -------------------------------------------------------------
    def local(self, stamp):
        """A time as people read it, in the club's time zone."""
        moment = datetime.fromtimestamp(stamp, self.zone)
        return "%s %d %s at %s" % (
            moment.strftime("%A"), moment.day, moment.strftime("%B %Y"),
            moment.strftime("%H:%M"))

    def started(self, trip):
        return self.now >= trip["starts_at"]

    def late_from(self, trip):
        return trip["starts_at"] - self.config["late_window_hours"] * 3600

    def is_late(self, trip):
        """In the last hours, when free places go to whoever accepts first."""
        return self.late_from(trip) <= self.now < trip["starts_at"]

    def deadline(self, trip, offer_until):
        """An offer ends at its own deadline or when the late window opens."""
        return min(offer_until, self.late_from(trip))

    def reminder_due(self, trip):
        start = datetime.fromtimestamp(trip["starts_at"], self.zone)
        day = start.date() - timedelta(days=self.config["reminder_days"])
        due = datetime(day.year, day.month, day.day, self.config["reminder_hour"],
                       tzinfo=self.zone).timestamp()
        return min(due, trip["starts_at"] - 3600)

    # -- writing -----------------------------------------------------------
    def log(self, action, actor=None, member=None, trip=None, **details):
        self.run(
            "INSERT INTO log (at, action, actor_id, member_id, trip_id, details) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            self.now, action, actor, member, trip, json.dumps(details))

    def mail(self, name, member_id=None, trip=None, address=None, on_behalf=False, **values):
        """Queues one email, worded by templates/<name>.txt."""
        if member_id is not None:
            member = self.member(member_id)
            values["name"] = member["name"]
        values.setdefault("name", "there")
        if trip is not None:
            values["title"] = trip["title"]
            values["when"] = self.local(trip["starts_at"])
        values["on_behalf"] = template("partials/on_behalf").strip() if on_behalf else ""
        first, _, body = template(name).partition("\n")
        subject = first.removeprefix("Subject:").strip()
        body = Template(body.lstrip("\n")).safe_substitute(values)
        while "\n\n\n" in body:
            body = body.replace("\n\n\n", "\n\n")
        self.run(
            "INSERT INTO mail (kind, member_id, address, trip_id, subject, body, created, "
            "next_attempt) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            VARIANT_OF.get(name, name), member_id, address,
            trip["id"] if trip is not None else None,
            Template(subject).safe_substitute(values), body, self.now, self.now)

    def drop_mail(self, member_id=None, trip_id=None, kinds=None):
        """Removes unsent mail that events have overtaken."""
        clauses, args = ["failed = 0"], []
        if member_id is not None:
            clauses.append("member_id = ?")
            args.append(member_id)
        if trip_id is not None:
            clauses.append("trip_id = ?")
            args.append(trip_id)
        if kinds:
            clauses.append("kind IN (%s)" % ",".join("?" * len(kinds)))
            args.extend(kinds)
        self.run("DELETE FROM mail WHERE " + " AND ".join(clauses), *args)

    # -- contacts ----------------------------------------------------------
    def contacts(self, trip_id):
        return self.all(
            "SELECT m.* FROM contacts c JOIN members m ON m.id = c.member_id "
            "WHERE c.trip_id = ? AND m.active = 1 AND m.organiser = 1 ORDER BY m.id", trip_id)

    def club_contact(self):
        if self.config["club_contact"]:
            return self.config["club_contact"]
        # The first organiser while still a member, otherwise another organiser.
        first = self.one("SELECT value FROM meta WHERE key = 'first_organiser'")[0]
        row = self.one(
            "SELECT email FROM members WHERE active = 1 AND (organiser = 1 OR id = ?) "
            "ORDER BY id != ?, id", int(first), int(first))
        return row["email"] if row else ""
