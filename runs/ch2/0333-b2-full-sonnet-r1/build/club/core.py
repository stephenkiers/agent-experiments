"""What every part of the service shares: storage, settings, time, the log and mail."""
from datetime import datetime, timedelta

from . import clock, wording
from .auth import LOGIN_URL
from .errors import Refused

DROPOUT_INSTRUCTIONS = (
    f"To drop out, log in at {LOGIN_URL} and drop out of this trip, "
    "or reply to this email and an organiser will do it for you.")


class Club:
    def __init__(self, db, config, now, mailer, templates):
        self.db = db
        self.config = config
        self.now = now
        self.mailer = mailer
        self.templates = templates

    # -- looking things up

    def member(self, member_id):
        member = self.db.one("SELECT * FROM members WHERE id = ?", member_id)
        if member is None:
            raise Refused("not_found", "There is no such member.")
        return member

    def trip(self, trip_id):
        trip = self.db.one("SELECT * FROM trips WHERE id = ?", trip_id)
        if trip is None:
            raise Refused("not_found", "There is no such trip.")
        return trip

    def contacts(self, trip_id):
        return self.db.all(
            "SELECT m.* FROM contacts c JOIN members m ON m.id = c.member_id "
            "WHERE c.trip_id = ? AND m.active = 1 AND m.organiser = 1 ORDER BY m.id", trip_id)

    # -- time

    def started(self, trip):
        return clock.parse(trip["starts_at"]) <= self.now()

    def late(self, trip):
        """Within late_window_hours of the start: freed places are offered, not given."""
        window = timedelta(hours=self.config.late_window_hours)
        return clock.parse(trip["starts_at"]) - self.now() <= window

    def reminder_due(self, trip):
        local = clock.parse(trip["starts_at"]).astimezone(self.config.timezone)
        day = local.date() - timedelta(days=self.config.reminder_days)
        return datetime(day.year, day.month, day.day, self.config.reminder_hour,
                        tzinfo=self.config.timezone)

    def local(self, stamped):
        """A stored time as ISO 8601 in the club's time zone."""
        return clock.parse(stamped).astimezone(self.config.timezone).isoformat()

    def spoken(self, stamped):
        local = clock.parse(stamped).astimezone(self.config.timezone)
        return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"

    # -- records and mail

    def record(self, actor, action, trip_id=None, member_id=None):
        self.db.insert("log", at=clock.stamp(self.now()), actor_id=actor["id"], action=action,
                       trip_id=trip_id, member_id=member_id)

    def reply_to(self, trip_id):
        addresses = [m["email"] for m in self.contacts(trip_id)]
        if addresses:
            return addresses
        if self.config.club_contact:
            return [self.config.club_contact]
        fallback = self.db.one(
            "SELECT email FROM members WHERE active = 1 AND organiser = 1 ORDER BY "
            "id != (SELECT CAST(value AS INTEGER) FROM meta WHERE key = 'first_organiser'), id")
        return [fallback["email"]]

    def send_login(self, member, link):
        subject, body = wording.render(self.templates, "login", name=member["name"], link=link)
        self.mailer.queue(member["email"], subject, body, "login", member_id=member["id"])

    def send_trip_mail(self, kind, member, trip, **values):
        """Mail about a trip. Nothing goes to switched-off members."""
        if not member["active"]:
            return
        values.setdefault("dropout_instructions", DROPOUT_INSTRUCTIONS)
        subject, body = wording.render(
            self.templates, kind, name=member["name"], title=trip["title"],
            starts_at=self.spoken(trip["starts_at"]), **values)
        self.mailer.queue(member["email"], subject, body, kind, self.reply_to(trip["id"]),
                          member_id=member["id"], trip_id=trip["id"],
                          time_version=trip["time_version"])
