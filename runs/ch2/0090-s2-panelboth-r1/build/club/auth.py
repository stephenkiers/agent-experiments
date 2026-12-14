"""Who is calling. AUTH=link (emailed links) or AUTH=header (a login system in front of us)."""
import hashlib
import secrets
from datetime import timedelta

from . import clock, mail, validate
from .errors import Refused, not_logged_in

LINK = "https://club.example/login?token="


def _hash(secret):
    """Only hashes are stored, so a copy of the database logs nobody in."""
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def _member_by_email(tx, address):
    return tx.one("SELECT * FROM members WHERE email_key = ? AND active = 1",
                  validate.email_key(address))


class LinkAuth:
    def request_link(self, tx, address):
        """Says nothing about whether the address is a member."""
        key = validate.email_key(address)
        hour_ago = clock.stamp(tx.time - timedelta(hours=1))
        tx.run("DELETE FROM login_requests WHERE at <= ?", hour_ago)
        recent = tx.one("SELECT COUNT(*) FROM login_requests WHERE email_key = ?", key)[0]
        if recent >= tx.settings.login_links_per_hour:
            return
        tx.run("INSERT INTO login_requests (email_key, at) VALUES (?, ?)", key, tx.now)
        member = _member_by_email(tx, address)
        if member is None:
            return
        token = secrets.token_urlsafe(32)
        expires = clock.stamp(tx.time + timedelta(days=tx.settings.login_link_days))
        tx.run("INSERT INTO login_tokens (hash, member_id, expires_at) VALUES (?, ?, ?)",
               _hash(token), member["id"], expires)
        mail.queue(tx, "login", member["email"], {"name": member["name"], "link": LINK + token},
                   member_id=member["id"], expires_at=expires)

    def log_in(self, tx, token):
        found = tx.one("SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id"
                       " WHERE t.hash = ? AND t.expires_at > ? AND m.active = 1",
                       _hash(token), tx.now)
        if found is None:
            raise Refused(401, "invalid_token",
                          "That link does not work any more. Please ask for a new one.")
        session = secrets.token_urlsafe(32)
        expires = clock.stamp(tx.time + timedelta(days=tx.settings.session_days))
        tx.run("INSERT INTO sessions (hash, member_id, expires_at) VALUES (?, ?, ?)",
               _hash(session), found["id"], expires)
        return {"session": session, "member_id": found["id"],
                "organiser": bool(found["organiser"])}

    def identify(self, tx, headers):
        scheme, _, session = (headers.get("Authorization") or "").partition(" ")
        if scheme.lower() == "bearer" and session.strip():
            member = tx.one("SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id"
                            " WHERE s.hash = ? AND s.expires_at > ? AND m.active = 1",
                            _hash(session.strip()), tx.now)
            if member is not None:
                return member
        raise not_logged_in()

    def log_out(self, tx, headers):
        session = headers.get("Authorization", "").partition(" ")[2].strip()
        tx.run("DELETE FROM sessions WHERE hash = ?", _hash(session))

    def log_out_everywhere(self, tx, member):
        tx.run("DELETE FROM sessions WHERE member_id = ?", member["id"])


class HeaderAuth:
    """Trusts X-Member-Email, so only the login system may be able to reach this server."""

    def request_link(self, tx, address):
        pass

    def log_in(self, tx, token):
        raise Refused(401, "invalid_token", "Log in through the club's login system.")

    def identify(self, tx, headers):
        address = headers.get("X-Member-Email")
        member = _member_by_email(tx, address) if address else None
        if member is None:
            raise not_logged_in()
        return member

    def log_out(self, tx, headers):
        pass

    def log_out_everywhere(self, tx, member):
        pass


METHODS = {"link": LinkAuth, "header": HeaderAuth}
