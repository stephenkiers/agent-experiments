"""What one unit of work needs: the transaction, the time, the settings, and how to tell people."""
import json

from .mail import compose
from .times import spoken


class Context:
    def __init__(self, conn, now, config, templates_dir, log_error):
        self.db, self.now, self.config = conn, now, config
        self.templates_dir, self.log_error = templates_dir, log_error
        self.user = None    # the logged-in member's row

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)

    def record(self, action, member_id=None, trip_id=None, automatic=False):
        by = None if automatic or self.user is None else self.user["id"]
        self.run("INSERT INTO log (at, by_id, action, member_id, trip_id) VALUES (?,?,?,?,?)",
                 self.now, by, action, member_id, trip_id)

    def contacts(self, trip_id):
        return self.all("SELECT m.* FROM contacts c JOIN members m ON m.id=c.member_id "
                        "WHERE c.trip_id=? AND m.active=1 ORDER BY m.id", trip_id)

    def club_address(self):
        return [self.config["club_contact"]] if self.config["club_contact"] else []

    def email(self, kind, to, *, member_id=None, about_id=None, trip=None, **values):
        """Queue one email. With a trip, replies go to its contacts."""
        reply_to = self.club_address()
        if trip is not None:
            reply_to = [c["email"] for c in self.contacts(trip["id"])] or reply_to
            values = {"trip_title": trip["title"],
                      "starts_at": spoken(trip["starts_at"], self.config["zone"]),
                      "meeting_point": trip["meeting_point"] or "not set yet", **values}
        subject, body = compose(self.templates_dir, kind, values, self.log_error)
        self.run("INSERT INTO mail (kind, recipient, subject, body, reply_to, member_id, about_id, "
                 "trip_id, starts_at) VALUES (?,?,?,?,?,?,?,?,?)",
                 kind, to, subject, body, json.dumps(reply_to), member_id, about_id,
                 trip and trip["id"], trip and trip["starts_at"])

    def tell(self, kind, member, trip=None, **values):
        """Email a member (who must still be in the club)."""
        if member["active"]:
            self.email(kind, member["email"], member_id=member["id"], trip=trip,
                       name=member["name"], **values)
