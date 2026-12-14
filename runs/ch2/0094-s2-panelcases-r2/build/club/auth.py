"""Login links and sessions.  Only hashes of tokens are stored with them."""
import hashlib
import secrets

from . import mail
from .errors import Refused
from .members import email_key

LINK = "https://club.example/login?token="
DAY = 86400


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "surrogatepass")).hexdigest()


def request_link(op, email):
    """Always answers the same, so nobody can find out who is a member."""
    reply = {"message": "If that address belongs to a member, a login link is on its way."}
    if not isinstance(email, str) or not email.strip() or len(email) > 320:
        return reply
    key = email_key(email)
    op.run("DELETE FROM login_requests WHERE at<=?", op.now - 3600)
    recent = op.one("SELECT COUNT(*) AS n FROM login_requests WHERE email_key=?", key)["n"]
    if recent >= op.config.login_links_per_hour:
        return reply
    op.run("INSERT INTO login_requests (email_key, at) VALUES (?,?)", key, op.now)
    member = op.one("SELECT id FROM members WHERE email_key=? AND active=1", key)
    if member:
        token = secrets.token_urlsafe(32)
        expires = op.now + op.config.login_link_days * DAY
        op.run("INSERT INTO login_tokens (hash, member_id, expires_at) VALUES (?,?,?)",
               _hash(token), member["id"], expires)
        mail.queue(op, "login", member["id"], expires_at=expires, link=LINK + token,
                   days=op.config.login_link_days)
    return reply


def log_in(op, token):
    found = isinstance(token, str) and op.one(
        "SELECT m.* FROM login_tokens t JOIN members m ON m.id=t.member_id"
        " WHERE t.hash=? AND t.expires_at>? AND m.active=1", _hash(token), op.now)
    if not found:
        raise Refused(401, "That login link is not valid. Please ask for a new one.")
    session = secrets.token_urlsafe(32)
    op.run("INSERT INTO sessions (hash, member_id, expires_at) VALUES (?,?,?)",
           _hash(session), found["id"], op.now + op.config.session_days * DAY)
    return {"session": session, "member_id": found["id"], "organiser": bool(found["organiser"])}


def member_for(op, session):
    member = session and op.one(
        "SELECT m.* FROM sessions s JOIN members m ON m.id=s.member_id"
        " WHERE s.hash=? AND s.expires_at>? AND m.active=1", _hash(session), op.now)
    if not member:
        raise Refused(401, "Please log in.")
    return member


def log_out(op, session):
    op.run("DELETE FROM sessions WHERE hash=?", _hash(session))
    return {}


def log_out_everywhere(op, member_id):
    """For a lost phone: ends every session and every login link already sent."""
    op.run("DELETE FROM sessions WHERE member_id=?", member_id)
    op.run("DELETE FROM login_tokens WHERE member_id=?", member_id)
    return {}
