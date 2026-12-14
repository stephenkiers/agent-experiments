"""One unit of work: a transaction plus the time, settings and person acting."""
import json


class Unit:
    def __init__(self, db, settings, now, templates):
        self.db = db
        self.settings = settings
        self.now = now
        self.templates = templates
        self.actor = None  # the logged-in member's row; None for the system itself

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)

    def record(self, action, trip_id=None, member_id=None, system=False, **details):
        """Add to the history organisers read at GET /log.

        `system` marks what the service did by itself, whoever's action set it off.
        """
        self.run("INSERT INTO log (at, actor_id, action, trip_id, member_id, details)"
                 " VALUES (?,?,?,?,?,?)",
                 self.now, self.actor["id"] if self.actor and not system else None, action,
                 trip_id, member_id, json.dumps(details))

    def mail(self, kind, to, values, reply_to=None, trip_id=None, member_id=None):
        """Queue an email. It is sent only if this unit of work is committed."""
        subject, body = self.templates.render(kind, values)
        if reply_to is None:
            reply_to = [self.settings.club_contact]
        self.run("INSERT INTO mail (recipient, subject, body, kind, reply_to, trip_id,"
                 " member_id, created_at) VALUES (?,?,?,?,?,?,?,?)",
                 to, subject, body, kind, json.dumps(reply_to), trip_id, member_id, self.now)
