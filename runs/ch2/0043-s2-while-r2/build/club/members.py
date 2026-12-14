"""Members, login links and sessions."""

import hashlib
import secrets

from . import bookings, emails
from .errors import Refused

LINK_LIFETIME = 7 * 24 * 3600
SESSION_LIFETIME = 90 * 24 * 3600


def clean_email(email):
    """Spaces are never significant; case is ignored when comparing (see email_key)."""
    return "".join(email.split())


def _key(email):
    return clean_email(email).casefold()


def _digest(secret):
    # Only hashes are stored, so a copy of the database can't be used to log in.
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def _by_email(tx, email):
    return tx.one("SELECT * FROM members WHERE email_key = ?", _key(email))


def active_member(tx, member_id):
    member = tx.one("SELECT * FROM members WHERE id = ? AND active", member_id)
    if member is None:
        raise Refused(404, "No such member.")
    return member


def add(tx, email, name, phone, organiser):
    email = clean_email(email)
    local, _, domain = email.rpartition("@")
    if not local or not domain:
        raise Refused(400, "That does not look like an email address.")
    existing = _by_email(tx, email)
    if existing is None:
        return tx.run(
            "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?, ?, ?, ?, ?)",
            email, _key(email), name, phone, organiser,
        ).lastrowid
    if existing["active"]:
        raise Refused(409, "There is already a member with that email address.")
    # Someone rejoining gets their old record, and so their trip history, back.
    tx.run(
        "UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
        email, name, phone, organiser, existing["id"],
    )
    return existing["id"]


def ensure_first_organiser(tx, email):
    existing = _by_email(tx, email)
    if existing is None:
        add(tx, email, "Organiser", "", True)
    elif tx.one("SELECT 1 FROM members WHERE organiser AND active") is None:
        tx.run("UPDATE members SET organiser = 1, active = 1 WHERE id = ?", existing["id"])


def listing(tx):
    rows = tx.all("SELECT * FROM members WHERE active ORDER BY name COLLATE NOCASE, id")
    return [
        {"id": m["id"], "email": m["email"], "name": m["name"], "phone": m["phone"],
         "organiser": bool(m["organiser"])}
        for m in rows
    ]


def remove(tx, member_id):
    """Switch a member off. Their past trips are kept; their future places are freed."""
    member = active_member(tx, member_id)
    others = "SELECT 1 FROM members WHERE organiser AND active AND id != ?"
    if member["organiser"] and tx.one(others, member_id) is None:
        raise Refused(409, "The club must keep at least one organiser.")
    tx.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    tx.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    tx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
    bookings.release_all(tx, member_id)


def send_login_link(tx, email):
    """Silently does nothing for strangers, so the reply does not reveal who is a member."""
    member = _by_email(tx, email)
    if member is None or not member["active"]:
        return
    token = secrets.token_urlsafe(24)
    tx.run("DELETE FROM login_tokens WHERE expires_at <= ?", tx.now)
    tx.run("INSERT INTO login_tokens VALUES (?, ?, ?)",
           _digest(token), member["id"], tx.now + LINK_LIFETIME)
    emails.login_link(tx, member, token)


def log_in(tx, token):
    row = tx.one(
        "SELECT member_id FROM login_tokens WHERE digest = ? AND expires_at > ?",
        _digest(token), tx.now,
    )
    if row is None:
        raise Refused(401, "That login link is not valid or has expired. Please ask for a new one.")
    member = active_member(tx, row["member_id"])
    session = secrets.token_urlsafe(32)
    tx.run("DELETE FROM sessions WHERE expires_at <= ?", tx.now)
    tx.run("INSERT INTO sessions VALUES (?, ?, ?)",
           _digest(session), member["id"], tx.now + SESSION_LIFETIME)
    return {"session": session, "member_id": member["id"], "organiser": bool(member["organiser"])}


def for_session(tx, session):
    member = tx.one(
        "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
        "WHERE s.digest = ? AND s.expires_at > ? AND m.active",
        _digest(session), tx.now,
    )
    if member is None:
        raise Refused(401, "Please log in.")
    return member
