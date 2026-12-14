"""Who is asking? Chosen by the AUTH setting.

`link`   (default) members ask for a login link by email, which gives them a session.
`header` something in front of this server has already identified them and passes their address in
         X-Member-Email. That something MUST remove any X-Member-Email sent by the public.
Either way the person must be a current member here.
"""
import hashlib
import secrets
from datetime import timedelta

from . import clock, mail, members, validate
from .db import insert
from .errors import Refused


def _hash(token):
    # Only hashes are stored, so a copy of the database cannot be used to log in.
    return hashlib.sha256(token.encode()).hexdigest()


def _not_logged_in():
    return Refused("Please log in.", 401)


class LinkAuth:
    def identify(self, tx, headers):
        scheme, _, token = headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not token.strip():
            raise _not_logged_in()
        member = tx.one(
            "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
            "WHERE s.token_hash = ? AND s.expires_at > ? AND m.active",
            _hash(token.strip()), tx.now_text)
        if member is None:
            raise _not_logged_in()
        return member

    def request_link(self, tx, body):
        """Says nothing about whether the address belongs to a member."""
        email = validate.address(body.get("email"))
        key = email.lower()
        hour_ago = clock.text(tx.now - timedelta(hours=1))
        tx.run("DELETE FROM login_requests WHERE at <= ?", hour_ago)
        recent = tx.one("SELECT COUNT(*) FROM login_requests WHERE email_key = ?", key)[0]
        if recent >= tx.config.login_links_per_hour:
            return
        insert(tx.conn, "login_requests", email_key=key, at=tx.now_text)
        member = members.by_address(tx, email)
        if member is None or not member["active"]:
            return
        token = secrets.token_urlsafe(24)
        expires = clock.text(tx.now + timedelta(days=tx.config.login_link_days))
        tx.run("DELETE FROM login_links WHERE expires_at <= ?", tx.now_text)
        insert(tx.conn, "login_links", token_hash=_hash(token), member_id=member["id"],
               expires_at=expires)
        mail.queue(tx, "login", "login", member,
                   {"link": f"https://club.example/login?token={token}",
                    "days": tx.config.login_link_days},
                   mail.club_reply_to(tx.config), expires_at=expires)

    def log_in(self, tx, body):
        token = body.get("token")
        member = isinstance(token, str) and tx.one(
            "SELECT m.* FROM login_links l JOIN members m ON m.id = l.member_id "
            "WHERE l.token_hash = ? AND l.expires_at > ? AND m.active", _hash(token), tx.now_text)
        if not member:
            raise Refused("That login link does not work any more. Please ask for a new one.", 401)
        session = secrets.token_urlsafe(32)
        tx.run("DELETE FROM sessions WHERE expires_at <= ?", tx.now_text)
        insert(tx.conn, "sessions", token_hash=_hash(session), member_id=member["id"],
               expires_at=clock.text(tx.now + timedelta(days=tx.config.session_days)))
        return {"session": session, "member_id": member["id"],
                "organiser": bool(member["organiser"])}

    def log_out(self, tx, headers):
        token = headers.get("Authorization", "").partition(" ")[2].strip()
        tx.run("DELETE FROM sessions WHERE token_hash = ?", _hash(token))


class HeaderAuth:
    def identify(self, tx, headers):
        values = headers.get_all("X-Member-Email") or []
        if len(values) != 1:  # two values means someone has added their own
            raise _not_logged_in()
        member = members.by_address(tx, "".join(values[0].split()))
        if member is None or not member["active"]:
            raise _not_logged_in()
        return member

    def request_link(self, tx, body):
        pass  # no links are sent

    def log_in(self, tx, body):
        raise Refused("Login links are not used here.", 404)

    def log_out(self, tx, headers):
        pass


METHODS = {"link": LinkAuth, "header": HeaderAuth}


def create(name):
    if name not in METHODS:
        raise SystemExit(f"unknown AUTH {name!r}; choose from: {', '.join(METHODS)}")
    return METHODS[name]()
