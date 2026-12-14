"""Login by emailed link, and sessions."""
import hashlib
import secrets
from datetime import timedelta

from . import clock, fields, mail, members
from .errors import Refused

LOGIN_DAYS = 7
SESSION_DAYS = 90


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def _issue(tx, kind, member_id, days):
    secret = secrets.token_urlsafe(32)
    tx.run("DELETE FROM tokens WHERE expires_at <= ?", clock.stamp(tx.now))
    tx.run("INSERT INTO tokens VALUES (?, ?, ?, ?)", _hash(secret), kind, member_id,
           clock.stamp(tx.now + timedelta(days=days)))
    return secret


def _owner(tx, kind, secret):
    return tx.one(
        "SELECT m.* FROM tokens t JOIN members m ON m.id = t.member_id "
        "WHERE t.hash = ? AND t.kind = ? AND t.expires_at > ? AND m.active",
        _hash(secret), kind, clock.stamp(tx.now))


def request_link(tx, body):
    """The reply is the same for strangers, so nobody can find out who is a member."""
    email = fields.text(body, "email", max_length=254)
    member = members.find_by_email(tx, email)
    if member and member["active"]:
        mail.login_link(tx, member, _issue(tx, "login", member["id"], LOGIN_DAYS), LOGIN_DAYS)
    return {}


def log_in(tx, body):
    """A link can be used more than once until it expires."""
    member = _owner(tx, "login", fields.text(body, "token"))
    if not member:
        raise Refused("That login link is not valid or has expired. Please ask for a new one.", 401)
    return {
        "session": _issue(tx, "session", member["id"], SESSION_DAYS),
        "member_id": member["id"],
        "organiser": bool(member["organiser"]),
    }


def member_for_session(tx, session):
    member = _owner(tx, "session", session) if session else None
    if not member:
        raise Refused("Please log in.", 401)
    return member
