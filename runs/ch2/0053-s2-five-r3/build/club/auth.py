"""Login links and sessions. Only hashes of the secrets are stored."""

import hashlib
import secrets
from datetime import timedelta

from . import clock, emails, validate
from .errors import Refused

LINK_LIFE = timedelta(days=7)
SESSION_LIFE = timedelta(days=90)


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def _issue(tx, table, member_id, life):
    secret = secrets.token_urlsafe(32)
    tx.execute(
        f"INSERT INTO {table} (hash, member_id, expires_at) VALUES (?, ?, ?)",
        _hash(secret), member_id, clock.stamp(tx.now + life),
    )
    return secret


def _holder(tx, table, secret):
    """The active member a secret belongs to, if it hasn't expired."""
    return tx.one(
        f"SELECT m.* FROM {table} t JOIN members m ON m.id = t.member_id "
        "WHERE t.hash = ? AND t.expires_at > ? AND m.active",
        _hash(secret), clock.stamp(tx.now),
    )


def request_link(tx, address):
    """Silently does nothing for strangers, so membership isn't revealed."""
    address = validate.text(address, "email", 254)
    member = tx.one(
        "SELECT * FROM members WHERE email_key = ? AND active", validate.email_key(address)
    )
    if member:
        token = _issue(tx, "login_tokens", member["id"], LINK_LIFE)
        tx.send(member["email"], emails.login(token))


def log_in(tx, token):
    member = _holder(tx, "login_tokens", token) if isinstance(token, str) else None
    if not member:
        raise Refused(401, "That login link isn't valid or has expired. Please ask for a new one.")
    return {
        "session": _issue(tx, "sessions", member["id"], SESSION_LIFE),
        "member_id": member["id"],
        "organiser": bool(member["organiser"]),
    }


def member_for_session(tx, authorization):
    scheme, _, secret = (authorization or "").partition(" ")
    member = _holder(tx, "sessions", secret.strip()) if scheme.lower() == "bearer" else None
    if not member:
        raise Refused(401, "Please log in")
    return member


def forget(tx, member_id):
    """Log a member out everywhere and void their login links."""
    tx.execute("DELETE FROM sessions WHERE member_id = ?", member_id)
    tx.execute("DELETE FROM login_tokens WHERE member_id = ?", member_id)
