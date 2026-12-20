"""One unit of work: a transaction, the time, the settings, and ways to
email people and write the history."""
from . import clock, templates


class Context:
    def __init__(self, conn, config, now, mailer, data_dir):
        self.conn = conn
        self.config = config
        self.now = now
        self.mailer = mailer
        self.data_dir = data_dir

    def one(self, sql, *args):
        return self.conn.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.conn.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.conn.execute(sql, args)

    def member(self, member_id):
        return self.one("SELECT * FROM members WHERE id = ?", member_id)

    def trip(self, trip_id):
        return self.one("SELECT * FROM trips WHERE id = ?", trip_id)

    def started(self, trip):
        return clock.stamp(self.now) >= trip["starts_at"]

    def log(self, action, actor_id, member_id=None, trip_id=None):
        self.run("INSERT INTO log (at, actor_id, action, member_id, trip_id) VALUES (?, ?, ?, ?, ?)",
                 clock.stamp(self.now), actor_id, action, member_id, trip_id)

    def contact_emails(self, trip):
        return [r["email"] for r in self.all(
            "SELECT m.email FROM contacts c JOIN members m ON m.id = c.member_id"
            " WHERE c.trip_id = ? AND m.active = 1 ORDER BY m.id", trip["id"])]

    def email(self, member, kind, trip=None, to=None, **values):
        """Email `member`. About a trip, replies go to its contacts; `to` sends
        the news about `member` to someone else (an organiser)."""
        address = to or member["email"]
        if not address:
            return
        replies = []
        values.setdefault("member_name", member["name"])
        if trip is not None:
            replies = self.contact_emails(trip)
            values.setdefault("trip_title", trip["title"])
            values.setdefault("trip_time",
                              clock.in_words(clock.parse(trip["starts_at"]), self.config.zone))
            values.setdefault("description", trip["description"])
            values.setdefault("reason", trip["cancel_reason"])
        if not replies and self.config.club_contact:
            replies = [self.config.club_contact]
        values = {k: v for k, v in values.items() if k in templates.KINDS[kind]}
        subject, body = templates.render(kind, values, self.data_dir)
        self.mailer.queue(self.conn, address, subject, body, kind, replies, trip)
