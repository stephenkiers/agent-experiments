"""Members, login links and sessions."""
import hashlib
import secrets

from . import bookings, messages, validate
from .errors import Refused

LOGIN_LINK_SECONDS = 7 * 24 * 3600
SESSION_SECONDS = 90 * 24 * 3600


def get(tx, member_id, active_only=True):
    row = None
    if type(member_id) is int and 0 < member_id < 2**63:
        row = tx.one("SELECT * FROM members WHERE id = ?", member_id)
    if row is None or (active_only and not row["active"]):
        raise Refused(404, "no such member")
    return row


def ensure_first_organiser(tx, address):
    if tx.one("SELECT 1 FROM members LIMIT 1") is None:
        add(tx, {"email": address, "name": "Organiser", "organiser": True})


def add(tx, data):
    """Add a member. Someone removed earlier gets their old record back."""
    address = validate.email(data.get("email"))
    details = (
        validate.text(data.get("name"), "name"),
        validate.text(data.get("phone"), "phone", limit=50, required=False),
        validate.flag(data.get("organiser", False), "organiser"),
    )
    existing = tx.one("SELECT * FROM members WHERE email = ?", address)
    if existing is None:
        return tx.run(
            "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
            address, *details,
        ).lastrowid
    if existing["active"]:
        raise Refused(409, "there is already a member with that email address")
    tx.run("UPDATE members SET name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
           *details, existing["id"])
    return existing["id"]


def update(tx, member_id, data):
    member = get(tx, member_id)
    if not data or set(data) - {"name", "phone"}:
        raise Refused(400, "only name and phone can be changed")
    name = validate.text(data.get("name", member["name"]), "name")
    phone = validate.text(data.get("phone", member["phone"]), "phone",
                          limit=50, required=False)
    tx.run("UPDATE members SET name = ?, phone = ? WHERE id = ?", name, phone, member_id)


def remove(tx, member_id):
    """Switch a member off. Past trips keep them; future places are freed."""
    member = get(tx, member_id, active_only=False)
    if not member["active"]:
        return
    if member["organiser"]:
        others = tx.one("SELECT 1 FROM members WHERE organiser AND active AND id != ?",
                        member_id)
        if others is None:
            raise Refused(409, "the club's only organiser cannot be removed")
    tx.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    tx.run("DELETE FROM credentials WHERE member_id = ?", member_id)
    tx.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    bookings.release_all(tx, member_id)


def listing(tx):
    return [
        {"id": row["id"], "email": row["email"], "name": row["name"],
         "phone": row["phone"], "organiser": bool(row["organiser"]),
         "active": bool(row["active"])}
        for row in tx.all("SELECT * FROM members ORDER BY name COLLATE NOCASE, id")
    ]


def _digest(secret):
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def _issue(tx, kind, member_id, lifetime):
    secret = secrets.token_urlsafe(32)
    tx.run("DELETE FROM credentials WHERE expires <= ?", tx.now)
    tx.run("INSERT INTO credentials (hash, kind, member_id, expires) VALUES (?, ?, ?, ?)",
           _digest(secret), kind, member_id, tx.now + lifetime)
    return secret


def _holder(tx, kind, secret):
    if not isinstance(secret, str):
        return None
    return tx.one(
        "SELECT members.* FROM credentials JOIN members ON members.id = member_id "
        "WHERE hash = ? AND kind = ? AND expires > ? AND active",
        _digest(secret), kind, tx.now,
    )


def request_login(tx, data):
    """Email a login link. Says nothing about whether the address is a member's."""
    address = validate.email(data.get("email"))
    member = tx.one("SELECT * FROM members WHERE email = ? AND active", address)
    if member is not None:
        token = _issue(tx, "login", member["id"], LOGIN_LINK_SECONDS)
        messages.login_link(tx, member, token)


def log_in(tx, data):
    member = _holder(tx, "login", data.get("token"))
    if member is None:
        raise Refused(401, "that login link is not valid or has expired")
    return {
        "session": _issue(tx, "session", member["id"], SESSION_SECONDS),
        "member_id": member["id"],
        "organiser": bool(member["organiser"]),
    }


def for_session(tx, session):
    member = _holder(tx, "session", session)
    if member is None:
        raise Refused(401, "please log in")
    return member
