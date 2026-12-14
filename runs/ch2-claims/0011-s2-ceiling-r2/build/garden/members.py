"""The membership list, login links and sessions."""

import hashlib
import secrets
from datetime import timedelta

from . import messages, validation
from .clock import format_time, parse_time
from .errors import Refusal

LINK_LIFETIME = timedelta(minutes=30)
TREASURER_SESSION = timedelta(hours=8)  # the shared laptop in the hall
MEMBER_SESSION = timedelta(days=30)


def _hash(secret):
    """Only hashes of links and sessions are kept."""
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


class Members:
    def __init__(self, db, clock, mailer):
        self._db = db
        self._clock = clock
        self._mailer = mailer

    # Membership

    def create_first_treasurer(self, email):
        """Only on the very first start; later changes are left alone."""
        with self._db.transaction():
            if not self._db.one("SELECT 1 FROM members"):
                self._insert(validation.email(email), "Treasurer", True, False)

    def _insert(self, email, name, treasurer, examiner):
        return self._db.execute(
            "INSERT INTO members (email, name, treasurer, examiner) VALUES (?, ?, ?, ?)",
            email, name, treasurer, examiner)

    def add(self, data):
        email = validation.email(data.get("email"))
        name = validation.text(data.get("name"), "name", "Please give their name.", 100).strip()
        treasurer = validation.flag(data, "treasurer")
        examiner = validation.flag(data, "examiner")
        if treasurer and examiner:
            raise Refusal("The examiner cannot also be a treasurer.", "examiner")
        with self._db.transaction():
            existing = self._db.one("SELECT * FROM members WHERE email = ?", email)
            if existing is None:
                return self._insert(email, name, treasurer, examiner)
            if not existing["removed"]:
                raise Refusal("Someone with that email address is already on the list.",
                              "email", status=409)
            # Someone rejoining gets their old record, and so their old claims.
            self._db.execute(
                "UPDATE members SET name = ?, treasurer = ?, examiner = ?, removed = 0 "
                "WHERE id = ?", name, treasurer, examiner, existing["id"])
            return existing["id"]

    def remove(self, member_id):
        with self._db.transaction():
            member = self._db.one(
                "SELECT * FROM members WHERE id = ? AND NOT removed", member_id)
            if member is None:
                raise Refusal("There is no such member.", status=404)
            if member["treasurer"] and len(self.treasurers()) == 1:
                raise Refusal("The last treasurer cannot be removed. "
                              "Add another treasurer first.", status=409)
            self._db.execute("UPDATE members SET removed = 1 WHERE id = ?", member_id)
            self._db.execute("DELETE FROM sessions WHERE member_id = ?", member_id)
            self._db.execute("DELETE FROM login_tokens WHERE member_id = ?", member_id)

    def treasurers(self):
        return self._db.all("SELECT * FROM members WHERE treasurer AND NOT removed")

    def get(self, member_id):
        """Any member, including one who has since left."""
        return self._db.one("SELECT * FROM members WHERE id = ?", member_id)

    # Logging in

    def request_link(self, data):
        email = validation.email(data.get("email"))
        with self._db.transaction():
            member = self._db.one(
                "SELECT * FROM members WHERE email = ? AND NOT removed", email)
            if member is None:
                raise Refusal("That address is not on the members' list. "
                              "Please ask the treasurer to add you.", "email", status=404)
            token = secrets.token_urlsafe(32)
            # Only the newest link works.
            self._db.execute("DELETE FROM login_tokens WHERE member_id = ?", member["id"])
            self._mailer.forget(email, "login")
            self._db.execute(
                "INSERT INTO login_tokens (hash, member_id, created) VALUES (?, ?, ?)",
                _hash(token), member["id"], format_time(self._clock.now()))
            self._mailer.queue(email, *messages.login(token))

    def log_in(self, data):
        token = data.get("token")
        refusal = Refusal("That login link has been used or has run out. "
                          "Please ask for a new one.", "token")
        if not isinstance(token, str):
            raise refusal
        with self._db.transaction():
            row = self._db.one("SELECT * FROM login_tokens WHERE hash = ?", _hash(token))
            now = self._clock.now()
            if row is None or now - parse_time(row["created"]) >= LINK_LIFETIME:
                raise refusal
            self._db.execute("DELETE FROM login_tokens WHERE hash = ?", row["hash"])
            session = secrets.token_urlsafe(32)
            self._db.execute(
                "INSERT INTO sessions (hash, member_id, created) VALUES (?, ?, ?)",
                _hash(session), row["member_id"], format_time(now))
            member = self.get(row["member_id"])
        return {"session": session, "member_id": member["id"],
                "treasurer": bool(member["treasurer"]),
                "examiner": bool(member["examiner"])}

    def signed_in(self, session):
        """The member a session belongs to, or a 401."""
        row = self._db.one(
            "SELECT m.*, s.created FROM sessions s JOIN members m ON m.id = s.member_id "
            "WHERE s.hash = ? AND NOT m.removed", _hash(session or ""))
        if row is not None:
            lifetime = TREASURER_SESSION if row["treasurer"] else MEMBER_SESSION
            if self._clock.now() - parse_time(row["created"]) < lifetime:
                return row
        raise Refusal("Please log in.", status=401)

    def log_out(self, session):
        self._db.execute("DELETE FROM sessions WHERE hash = ?", _hash(session))
