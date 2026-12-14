"""Who is calling. Two ways, chosen by the AUTH setting: see README.md."""

import hashlib
import secrets

from . import fields, members
from .errors import Refused
from .mail import LOGIN_LINK

LINK_LIFETIME = 7 * 86400
SESSION_LIFETIME = 90 * 86400
LINKS_PER_HOUR = 3
NOT_LOGGED_IN = "Please log in to the club to do that."
LINK_SENT = "If that address belongs to a member, a login link is on its way."


def _hash(secret):
    # Only hashes are stored, so a copy of the database logs nobody in.
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


class LinkAuth:
    """Members log in with a link sent by email."""

    def request_link(self, service, body, now):
        """The reply is the same whether or not the address belongs to a member."""
        address = fields.email(body)
        key = fields.email_key(address)
        db = service.db
        db.run("DELETE FROM login_requests WHERE at <= ?", now - 3600)
        recent = db.one("SELECT COUNT(*) AS n FROM login_requests WHERE email_key = ?", key)
        if recent["n"] < LINKS_PER_HOUR:
            db.run("INSERT INTO login_requests (email_key, at) VALUES (?, ?)", key, now)
            member = members.by_email(service, address)
            if member:
                token = secrets.token_urlsafe(32)
                db.run("INSERT INTO login_tokens VALUES (?, ?, ?)",
                       _hash(token), member["id"], now + LINK_LIFETIME)
                service.queue_mail("login", member, now, link=LOGIN_LINK + token)
        return {"message": LINK_SENT}

    def log_in(self, service, body, now):
        token = body.get("token")
        row = isinstance(token, str) and service.db.one(
            "SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id "
            "WHERE t.hash = ? AND t.expires > ? AND m.active = 1", _hash(token), now)
        if not row:
            raise Refused(401, "That login link no longer works, so please ask for a new one.")
        session = secrets.token_urlsafe(32)
        service.db.run("DELETE FROM sessions WHERE expires <= ?", now)
        service.db.run("INSERT INTO sessions VALUES (?, ?, ?)",
                       _hash(session), row["id"], now + SESSION_LIFETIME)
        return {"session": session, "member_id": row["id"], "organiser": bool(row["organiser"])}

    def caller(self, service, headers, now):
        scheme, _, session = headers.get("authorization", "").partition(" ")
        member = scheme.lower() == "bearer" and service.db.one(
            "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
            "WHERE s.hash = ? AND s.expires > ? AND m.active = 1", _hash(session.strip()), now)
        if not member:
            raise Refused(401, NOT_LOGGED_IN)
        return member


class HeaderAuth:
    """Another system has already logged the person in and names them in a header.

    Only safe when the server can be reached through that system alone.
    """

    def request_link(self, service, body, now):
        raise Refused(403, "Login links are not used here, so please log in the usual way.")

    log_in = request_link

    def caller(self, service, headers, now):
        address = headers.get("x-member-email", "")
        member = address and members.by_email(service, address)
        if not member:
            raise Refused(401, NOT_LOGGED_IN)
        return member


METHODS = {"": LinkAuth, "link": LinkAuth, "header": HeaderAuth}
