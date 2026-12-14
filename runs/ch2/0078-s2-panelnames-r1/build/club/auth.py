"""Signing in by emailed link. Only hashes of links and sessions are stored."""

import hashlib
import secrets

from . import mail, members, validate
from .errors import Refused

LINK_LIFE = 7 * 24 * 3600
SESSION_LIFE = 90 * 24 * 3600
LINKS_PER_HOUR = 3
LINK = "https://club.example/login?token="


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def _issue(tx, table, member_id, life):
    token = secrets.token_urlsafe(32)
    tx.run(f"INSERT INTO {table} (token_hash, member_id, expires_at) VALUES (?, ?, ?)",
           _hash(token), member_id, tx.now + life)
    return token


def request_link(tx, address):
    """Says nothing either way, so nobody can find out who is in the club."""
    if not isinstance(address, str):
        raise Refused(400, "Please give your email address.")
    address = validate.clean_email(address)
    if not validate.is_email(address):
        return
    key = validate.email_key(address)
    recent = tx.one("SELECT COUNT(*) FROM login_requests WHERE email_key = ? AND at > ?",
                    key, tx.now - 3600)[0]
    if recent >= LINKS_PER_HOUR:
        return
    tx.run("INSERT INTO login_requests (email_key, at) VALUES (?, ?)", key, tx.now)
    member = members.find_by_email(tx, address)
    if member is not None and member["active"]:
        token = _issue(tx, "login_tokens", member["id"], LINK_LIFE)
        mail.queue(tx, "login", to=member["email"], member_id=member["id"], name=member["name"],
                   link=LINK + token, expires_at=tx.now + LINK_LIFE)


def _member_for(tx, table, token):
    return tx.one(
        f"SELECT m.* FROM {table} s JOIN members m ON m.id = s.member_id"
        " WHERE s.token_hash = ? AND s.expires_at > ? AND m.active = 1", _hash(token), tx.now)


def log_in(tx, token):
    member = _member_for(tx, "login_tokens", token) if isinstance(token, str) else None
    if member is None:
        raise Refused(401, "That sign-in link doesn't work any more. Please ask for a new one.")
    return {"session": _issue(tx, "sessions", member["id"], SESSION_LIFE),
            "member_id": member["id"], "organiser": bool(member["organiser"])}


def signed_in(tx, session):
    member = _member_for(tx, "sessions", session) if session else None
    if member is None:
        raise Refused(401, "Please sign in first.")
    return member


def log_out(tx, session):
    tx.run("DELETE FROM sessions WHERE token_hash = ?", _hash(session))


def log_out_everywhere(tx, member_id):
    tx.run("DELETE FROM sessions WHERE member_id = ?", member_id)
