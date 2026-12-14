"""Logging in by emailed link."""
import hashlib
import secrets

from .clock import DAY, HOUR
from .errors import Refused
from .members import email_key, public_member


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def request_link(tx, email):
    """Says nothing about whether the address belongs to a member."""
    key = email_key(email)
    tx.run("DELETE FROM login_requests WHERE at <= ?", tx.now - HOUR)
    recent = tx.one("SELECT COUNT(*) FROM login_requests WHERE email_key = ?", key)[0]
    if recent >= tx.config["login_links_per_hour"]:
        return
    tx.run("INSERT INTO login_requests VALUES (?, ?)", key, tx.now)
    member = tx.one("SELECT * FROM members WHERE email_key = ? AND active = 1", key)
    if not member:
        return
    token = secrets.token_urlsafe(32)
    days = tx.config["login_link_days"]
    tx.run("INSERT INTO login_tokens VALUES (?, ?, ?)", _hash(token), member["id"], tx.now + days * DAY)
    tx.mail("login", member["email"], name=member["name"], days=days,
            link=f"https://club.example/login?token={token}")


def log_in(tx, token):
    member = tx.one(
        "SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id"
        " WHERE t.hash = ? AND t.expires_at > ? AND m.active = 1", _hash(token), tx.now)
    if not member:
        raise Refused("That login link doesn't work any more. Please ask for a new one.", 401)
    session = secrets.token_urlsafe(32)
    tx.run("INSERT INTO sessions VALUES (?, ?, ?)",
           _hash(session), member["id"], tx.now + tx.config["session_days"] * DAY)
    return {"session": session, **public_member(member)}


def member_for_session(tx, session):
    member = tx.one(
        "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id"
        " WHERE s.hash = ? AND s.expires_at > ? AND m.active = 1", _hash(session), tx.now)
    if not member:
        raise Refused("Please log in.", 401)
    return member


def log_out(tx, session):
    tx.run("DELETE FROM sessions WHERE hash = ?", _hash(session))


def log_out_everywhere(tx, member_id):
    """Ends every session and cancels every unused link."""
    tx.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    tx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
