"""Members, login links and sessions."""

import secrets
from datetime import timedelta

from . import fields
from .clock import format_time
from .errors import Refused

LOGIN_LIFETIME = timedelta(days=7)
SESSION_LIFETIME = timedelta(days=90)


class Members:
    def __init__(self, db, mailer):
        self.db = db
        self.mailer = mailer

    def bootstrap(self, organiser_email):
        """On the very first start, create the first organiser."""
        if self.db.execute("SELECT 1 FROM members LIMIT 1").fetchone():
            return
        address = fields.email({"email": organiser_email})
        self.db.execute(
            "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, '', 1)",
            (address, address.split("@")[0]))

    def active(self, member_id):
        """The current member with this id, or a 404."""
        row = None
        if type(member_id) is int and 0 < member_id < 2**63:
            row = self.db.execute(
                "SELECT * FROM members WHERE id = ? AND active", (member_id,)).fetchone()
        if row is None:
            raise Refused(404, "no such member")
        return row

    # -- logging in --------------------------------------------------------

    def request_login(self, body, now):
        address = fields.email(body)
        member = self.db.execute(
            "SELECT * FROM members WHERE email = ? AND active", (address,)).fetchone()
        if member:  # the reply is the same either way, so membership stays private
            self.mailer.login_link(member, self._issue("login", member["id"], now + LOGIN_LIFETIME))
        return {}

    def log_in(self, body, now):
        member = self._holder("login", body.get("token"), now)
        if member is None:
            raise Refused(401, "that login link is not valid; please ask for a new one")
        return {
            "session": self._issue("session", member["id"], now + SESSION_LIFETIME),
            "member_id": member["id"],
            "organiser": bool(member["organiser"]),
        }

    def from_session(self, session, now):
        member = self._holder("session", session, now)
        if member is None:
            raise Refused(401, "please log in")
        return member

    def _issue(self, kind, member_id, expires):
        secret = secrets.token_urlsafe(32)
        self.db.execute("INSERT INTO credentials VALUES (?, ?, ?, ?)",
                        (secret, kind, member_id, format_time(expires)))
        return secret

    def _holder(self, kind, secret, now):
        if not isinstance(secret, str) or not secret.isascii():
            return None
        return self.db.execute(
            "SELECT m.* FROM credentials c JOIN members m ON m.id = c.member_id"
            " WHERE c.secret = ? AND c.kind = ? AND c.expires > ? AND m.active",
            (secret, kind, format_time(now))).fetchone()

    # -- managing members (organisers) -------------------------------------

    def list_all(self):
        rows = self.db.execute(
            "SELECT id, email, name, phone, organiser FROM members WHERE active"
            " ORDER BY name COLLATE NOCASE, id")
        return {"members": [{**dict(r), "organiser": bool(r["organiser"])} for r in rows]}

    def add(self, body):
        values = (
            fields.email(body),
            fields.text(body, "name"),
            fields.text(body, "phone", required=False),
            fields.flag(body, "organiser"),
        )
        old = self.db.execute(
            "SELECT id, active FROM members WHERE email = ?", (values[0],)).fetchone()
        if old and old["active"]:
            raise Refused(409, "there is already a member with that email address")
        if old:  # rejoining: the same record, so their trip history stays with them
            self.db.execute(
                "UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1"
                " WHERE id = ?", (*values, old["id"]))
            return {"id": old["id"]}
        cursor = self.db.execute(
            "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)", values)
        return {"id": cursor.lastrowid}

    def edit(self, member_id, body):
        member = self.active(member_id)
        address = fields.email(body) if "email" in body else member["email"]
        name = fields.text(body, "name") if "name" in body else member["name"]
        phone = (fields.text(body, "phone", required=False)
                 if "phone" in body else member["phone"])
        organiser = fields.flag(body, "organiser", bool(member["organiser"]))
        if member["organiser"] and not organiser:
            self._keep_an_organiser(member_id)
        if address != member["email"]:
            if self.db.execute("SELECT 1 FROM members WHERE email = ?", (address,)).fetchone():
                raise Refused(409, "that email address belongs to another member record")
            # Links already sent to the old address must stop working.
            self.db.execute(
                "DELETE FROM credentials WHERE member_id = ? AND kind = 'login'", (member_id,))
        self.db.execute(
            "UPDATE members SET email = ?, name = ?, phone = ?, organiser = ? WHERE id = ?",
            (address, name, phone, organiser, member_id))
        return {}

    def switch_off(self, member_id):
        """Remove a member's access.  Their trips are dealt with by Trips."""
        member = self.active(member_id)
        if member["organiser"]:
            self._keep_an_organiser(member_id)
        self.db.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
        self.db.execute("DELETE FROM credentials WHERE member_id = ?", (member_id,))

    def _keep_an_organiser(self, leaving_id):
        other = self.db.execute(
            "SELECT 1 FROM members WHERE organiser AND active AND id != ?", (leaving_id,))
        if other.fetchone() is None:
            raise Refused(409, "the club needs at least one organiser")
