"""Members, login links and sessions."""

import hashlib
import secrets
import unicodedata

from . import bookings, messages
from .errors import Refused, bad_request, not_found

LINK_SECONDS = 7 * 24 * 3600
SESSION_SECONDS = 90 * 24 * 3600


def email_key(email):
    """The form in which addresses are compared: no spaces, no capitals."""
    return "".join(email.split()).lower()


def clean_email(value):
    if not isinstance(value, str):
        raise bad_request("An email address is needed.")
    email = "".join(value.split())
    local, at, domain = email.partition("@")
    if (not at or not local or not domain or "@" in domain or len(email) > 254
            or not email.isprintable() or any(c in email for c in ",;<>")):
        raise bad_request("That is not a single email address.")
    return email


def clean_text(value, what, required=True, limit=200):
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise bad_request("The %s must be text." % what)
    text = " ".join(value.split())  # also turns pasted odd spaces into plain ones
    if required and not text:
        raise bad_request("A %s is needed." % what)
    if len(text) > limit or any(unicodedata.category(c) == "Cc" for c in text):
        raise bad_request("The %s is too long or has characters that are not allowed." % what)
    return text


def find(tx, member_id):
    return tx.one("SELECT * FROM members WHERE id = ?", member_id)


def find_active(tx, member_id):
    member = find(tx, member_id)
    if member is None or not member["active"]:
        raise not_found("There is no such member.")
    return member


def by_email(tx, email):
    return tx.one("SELECT * FROM members WHERE email_key = ?", email_key(email))


def ensure_first_organiser(tx, email):
    """On the very first start, create the organiser named by ORGANISER_EMAIL."""
    if tx.one("SELECT 1 FROM members LIMIT 1"):
        return
    email = clean_email(email)
    tx.run(
        "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?, ?, ?, '', 1)",
        email, email_key(email), "Organiser",
    )


def add(tx, data):
    email = clean_email(data.get("email"))
    name = clean_text(data.get("name"), "name")
    phone = clean_text(data.get("phone"), "phone number", required=False, limit=40)
    organiser = data.get("organiser", False)
    if not isinstance(organiser, bool):
        raise bad_request("organiser must be true or false.")
    existing = by_email(tx, email)
    if existing is None:
        return tx.run(
            "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?, ?, ?, ?, ?)",
            email, email_key(email), name, phone, organiser,
        ).lastrowid
    if existing["active"]:
        raise Refused("A member with that email address already exists.")
    tx.run(
        "UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
        email, name, phone, organiser, existing["id"],
    )
    return existing["id"]


def remove(tx, member_id):
    """Switch a member off. Past trips keep them; upcoming places are passed on."""
    member = find(tx, member_id)
    if member is None:
        raise not_found("There is no such member.")
    if not member["active"]:
        return
    if member["organiser"]:
        others = tx.one(
            "SELECT 1 FROM members WHERE organiser AND active AND id != ?", member_id)
        if others is None:
            raise Refused("The club's last organiser cannot be removed.")
    tx.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    tx.run("DELETE FROM credentials WHERE member_id = ?", member_id)
    tx.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    tx.run("DELETE FROM mail WHERE recipient = ?", member["email"])
    bookings.release_all(tx, member)


def _digest(secret):
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def _issue(tx, kind, member_id, lifetime):
    secret = secrets.token_urlsafe(32)
    tx.run("DELETE FROM credentials WHERE expires_at <= ?", tx.now)
    tx.run(
        "INSERT INTO credentials (hash, kind, member_id, expires_at) VALUES (?, ?, ?, ?)",
        _digest(secret), kind, member_id, tx.now + lifetime,
    )
    return secret


def _holder(tx, kind, secret):
    return tx.one(
        "SELECT m.* FROM credentials c JOIN members m ON m.id = c.member_id"
        " WHERE c.hash = ? AND c.kind = ? AND c.expires_at > ? AND m.active",
        _digest(secret), kind, tx.now,
    )


def request_link(tx, email):
    """Email a login link. Says nothing about whether the address is a member's."""
    if not isinstance(email, str):
        raise bad_request("An email address is needed.")
    member = by_email(tx, email)
    if member is not None and member["active"]:
        token = _issue(tx, "link", member["id"], LINK_SECONDS)
        messages.login_link(tx, member, token, tx.now + LINK_SECONDS)


def log_in(tx, token):
    member = _holder(tx, "link", token) if isinstance(token, str) else None
    if member is None:
        raise Refused("That login link is not valid or has expired.", 401)
    return {
        "session": _issue(tx, "session", member["id"], SESSION_SECONDS),
        "member_id": member["id"],
        "organiser": bool(member["organiser"]),
    }


def from_session(tx, session):
    member = _holder(tx, "session", session) if session else None
    if member is None:
        raise Refused("Please log in.", 401)
    return member
