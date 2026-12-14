"""Members, login links and sessions."""
import hashlib
import secrets
from datetime import timedelta

from . import bookings, clock, fields, mail
from .errors import Refused

LOGIN_LINK_LIFE = timedelta(days=7)
SESSION_LIFE = timedelta(days=90)


def get(tx, member_id):
    """An active member, or a 404."""
    member = tx.one("SELECT * FROM members WHERE id = ? AND active", member_id)
    if not member:
        raise Refused(404, "no such member")
    return member


def ensure_first_organiser(tx, address):
    address = fields.email({"email": address})
    if not tx.one("SELECT 1 FROM members WHERE email = ?", address):
        tx.run("INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, '', 1)",
               address, address.partition("@")[0])


def add(tx, body, restore_removed=True):
    """Add a member. Adding a removed member's email again switches the old record back on."""
    address = fields.email(body)
    name = fields.text(body, "name")
    phone = fields.text(body, "phone", required=False, limit=50)
    organiser = fields.flag(body, "organiser")
    old = tx.one("SELECT * FROM members WHERE email = ?", address)
    if old and old["active"]:
        raise Refused(409, "there is already a member with that email address")
    if old and not restore_removed:
        raise Refused(409, "this member was removed from the club")
    if old:
        tx.run("UPDATE members SET name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
               name, phone, organiser, old["id"])
        return old["id"]
    return tx.run("INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
                  address, name, phone, organiser).lastrowid


def remove(tx, member_id):
    """Switch a member off. Their record stays for the history of past trips."""
    member = get(tx, member_id)
    if member["organiser"] and not tx.one(
            "SELECT 1 FROM members WHERE organiser AND active AND id != ?", member_id):
        raise Refused(409, "the club needs at least one organiser")
    tx.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    tx.run("DELETE FROM tokens WHERE member_id = ?", member_id)
    tx.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    bookings.release_all(tx, member_id)


def listing(tx):
    rows = tx.all("SELECT * FROM members WHERE active ORDER BY name COLLATE NOCASE, id")
    return [{"id": m["id"], "email": m["email"], "name": m["name"], "phone": m["phone"],
             "organiser": bool(m["organiser"])} for m in rows]


def _hash(secret):
    return hashlib.sha256(secret.encode()).hexdigest()


def _issue(tx, kind, member_id, life):
    secret = secrets.token_urlsafe(32)
    tx.run("DELETE FROM tokens WHERE expires_at <= ?", clock.to_text(tx.now))
    tx.run("INSERT INTO tokens (hash, kind, member_id, expires_at) VALUES (?, ?, ?, ?)",
           _hash(secret), kind, member_id, clock.to_text(tx.now + life))
    return secret


def _holder(tx, kind, secret):
    return tx.one(
        "SELECT m.* FROM tokens t JOIN members m ON m.id = t.member_id "
        "WHERE t.hash = ? AND t.kind = ? AND t.expires_at > ? AND m.active",
        _hash(secret), kind, clock.to_text(tx.now))


def request_login(tx, body):
    """Email a link if the address is a member's. The reply never says whether it is."""
    member = tx.one("SELECT * FROM members WHERE email = ? AND active", fields.email(body))
    if member:
        mail.login_link(tx, member, _issue(tx, "login", member["id"], LOGIN_LINK_LIFE))


def log_in(tx, body):
    member = _holder(tx, "login", fields.text(body, "token"))
    if not member:
        raise Refused(401, "this login link is not valid or has expired; ask for a new one")
    return {"session": _issue(tx, "session", member["id"], SESSION_LIFE),
            "member_id": member["id"], "organiser": bool(member["organiser"])}


def for_session(tx, session):
    member = _holder(tx, "session", session)
    if not member:
        raise Refused(401, "please log in")
    return member
