"""Who is calling. AUTH=link (emailed login links) or AUTH=header (national login)."""
import hashlib
import secrets
from datetime import timedelta

from . import clock, validate
from .errors import Refused

LOGIN_URL = "https://club.example/login"


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "surrogatepass")).hexdigest()


def _not_logged_in():
    return Refused("not_logged_in", "Please log in.")


class LinkAuth:
    def __init__(self, club):
        self.club = club
        self.db = club.db

    def request_link(self, address):
        """Says nothing about whether the address belongs to a member."""
        key = validate.email_key(validate.email(address))
        now = self.club.now()
        recent = self.db.one(
            "SELECT COUNT(*) AS n FROM login_requests WHERE email_key = ? AND at > ? AND at <= ?",
            key, clock.stamp(now - timedelta(hours=1)), clock.stamp(now))["n"]
        if recent >= self.club.config.login_links_per_hour:
            return
        self.db.insert("login_requests", email_key=key, at=clock.stamp(now))
        member = self.db.one("SELECT * FROM members WHERE email_key = ? AND active = 1", key)
        if member:
            token = secrets.token_urlsafe(32)
            expires = now + timedelta(days=self.club.config.login_link_days)
            self.db.insert("login_tokens", token_hash=_hash(token), member_id=member["id"],
                           expires_at=clock.stamp(expires))
            self.club.send_login(member, f"{LOGIN_URL}?token={token}")

    def log_in(self, token):
        if not isinstance(token, str):
            raise validate.invalid("A token is needed.")
        row = self._lookup("login_tokens", token)
        if row is None:
            raise Refused("invalid_token", "That link is no longer valid. Please ask for a new one.")
        session = secrets.token_urlsafe(32)
        expires = self.club.now() + timedelta(days=self.club.config.session_days)
        self.db.insert("sessions", token_hash=_hash(session), member_id=row["id"],
                       expires_at=clock.stamp(expires))
        return {"session": session, "member_id": row["id"], "organiser": bool(row["organiser"])}

    def _lookup(self, table, token):
        """The active member holding this unexpired token, or None."""
        return self.db.one(
            f"SELECT m.* FROM {table} t JOIN members m ON m.id = t.member_id "
            "WHERE t.token_hash = ? AND t.expires_at > ? AND m.active = 1",
            _hash(token), clock.stamp(self.club.now()))

    def _session_token(self, headers):
        scheme, _, token = (headers.get("Authorization") or "").partition(" ")
        return token.strip() if scheme.lower() == "bearer" else ""

    def identify(self, headers):
        member = self._lookup("sessions", self._session_token(headers))
        if member is None:
            raise _not_logged_in()
        return member

    def log_out(self, headers, member, everywhere):
        if everywhere:
            self.db.run("DELETE FROM sessions WHERE member_id = ?", member["id"])
        else:
            self.db.run("DELETE FROM sessions WHERE token_hash = ?",
                        _hash(self._session_token(headers)))


class HeaderAuth:
    """Trusts X-Member-Email. Only safe if nothing but the login system can reach us."""

    def __init__(self, club):
        self.db = club.db

    def request_link(self, address):
        pass  # no links are sent

    def log_in(self, token):
        raise Refused("not_found", "Log in through the national login.")

    def identify(self, headers):
        key = validate.email_key(headers.get("X-Member-Email") or "")
        member = self.db.one("SELECT * FROM members WHERE email_key = ? AND active = 1", key)
        if member is None:
            raise _not_logged_in()
        return member

    def log_out(self, headers, member, everywhere):
        pass  # the national login owns the session


METHODS = {"link": LinkAuth, "header": HeaderAuth}
