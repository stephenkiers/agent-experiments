"""Logging in. Either by emailed link (the default) or, with AUTH=header, by
trusting an X-Member-Email header set by whatever sits in front of us."""
import hashlib
import secrets
from datetime import timedelta

from . import members
from .clock import stored
from .errors import Refusal

LINK = "https://club.example/login?token="
LINK_LIFETIME = timedelta(days=7)
SESSION_LIFETIME = timedelta(days=90)
LINKS_PER_HOUR = 3


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


class LinkAuth:
    def __init__(self, club):
        self.club = club

    def request_link(self, conn, email):
        """Says nothing about whether the address belongs to a member."""
        email = members.normalise_email(email)
        if not members.valid_email(email):
            raise Refusal("That does not look like an email address.")
        now = self.club.clock.now()
        hour_ago = stored(now - timedelta(hours=1))
        conn.execute("DELETE FROM login_requests WHERE at <= ?", (hour_ago,))
        recent = conn.execute("SELECT COUNT(*) FROM login_requests WHERE email = ?",
                              (email,)).fetchone()[0]
        if recent >= LINKS_PER_HOUR:
            return
        conn.execute("INSERT INTO login_requests VALUES (?, ?)", (email, stored(now)))

        member = members.by_email(conn, email)
        if not member or not member["active"]:
            return
        token = secrets.token_urlsafe(32)
        conn.execute("INSERT INTO login_links VALUES (?, ?, ?)",
                     (_hash(token), member["id"], stored(now + LINK_LIFETIME)))
        contact = self.club.config["club_contact"]
        self.club.mailer.queue(conn, "login", member["email"], [contact] if contact else [],
                               name=member["name"], link=LINK + token, contacts=contact or "")

    def log_in(self, conn, token):
        now = self.club.clock.now()
        for table in ("sessions", "login_links"):
            conn.execute(f"DELETE FROM {table} WHERE expires_at <= ?", (stored(now),))
        row = conn.execute("SELECT * FROM login_links WHERE hash = ? AND expires_at > ?",
                           (_hash(token), stored(now))).fetchone()
        if row is None:
            raise Refusal("That login link is no longer valid. Please ask for a new one.", 401)
        member = members.get(conn, row["member_id"])
        session = secrets.token_urlsafe(32)
        conn.execute("INSERT INTO sessions VALUES (?, ?, ?)",
                     (_hash(session), member["id"], stored(now + SESSION_LIFETIME)))
        return {"session": session, "member_id": member["id"],
                "organiser": bool(member["organiser"])}

    def identify(self, conn, headers):
        scheme, _, session = headers.get("Authorization", "").partition(" ")
        if scheme.lower() == "bearer":
            row = conn.execute("SELECT * FROM sessions WHERE hash = ? AND expires_at > ?",
                               (_hash(session.strip()), stored(self.club.clock.now()))).fetchone()
            if row:
                member = members.get(conn, row["member_id"])
                if member["active"]:
                    return member
        raise Refusal("Please log in to carry on.", 401)


class HeaderAuth:
    def __init__(self, club):
        self.club = club

    def request_link(self, conn, email):
        raise Refusal("Login links are not used by this club.", 403)

    def log_in(self, conn, token):
        raise Refusal("Login links are not used by this club.", 403)

    def identify(self, conn, headers):
        member = members.by_email(conn, headers.get("X-Member-Email", ""))
        if member and member["active"]:
            return member
        raise Refusal("Please log in as a member of the club.", 401)


METHODS = {"": LinkAuth, "link": LinkAuth, "header": HeaderAuth}
