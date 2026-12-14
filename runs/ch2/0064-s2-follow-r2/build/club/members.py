"""Members, login links and sessions."""

import hashlib
import secrets

from . import mail, validate
from .errors import Refused

LINK_LIFETIME = 7 * 86400
SESSION_LIFETIME = 90 * 86400
LOGIN_URL = "https://club.example/login?token="


def get(db, member_id, active_only=True):
    row = None
    if isinstance(member_id, int) and not isinstance(member_id, bool) and 0 < member_id < 2**63:
        row = db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    if row is None or (active_only and not row["active"]):
        raise Refused(404, "There is no such member.")
    return row


def by_email(db, address):
    return db.execute("SELECT * FROM members WHERE email = ?", (address,)).fetchone()


def add(db, data):
    """Add a member. A removed member added again gets their old record back."""
    address = validate.email(data.get("email"))
    name = validate.text(data.get("name"), "name")
    phone = validate.text(data.get("phone"), "phone", 50, required=False)
    organiser = validate.boolean(data.get("organiser", False), "organiser")
    existing = by_email(db, address)
    if existing is None:
        return db.execute(
            "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
            (address, name, phone, organiser),
        ).lastrowid
    if existing["active"]:
        raise Refused(409, "There is already a member with that email address.")
    db.execute(
        "UPDATE members SET name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
        (name, phone, organiser, existing["id"]),
    )
    return existing["id"]


def update(db, member_id, data):
    member = get(db, member_id)
    if set(data) - {"name", "phone"}:
        raise Refused(400, "Only 'name' and 'phone' can be changed.")
    name = validate.text(data.get("name", member["name"]), "name")
    phone = validate.text(data.get("phone", member["phone"]), "phone", 50, required=False)
    db.execute("UPDATE members SET name = ?, phone = ? WHERE id = ?", (name, phone, member_id))


def listing(db):
    rows = db.execute("SELECT * FROM members WHERE active ORDER BY name COLLATE NOCASE, id")
    return [{"id": r["id"], "name": r["name"], "email": r["email"], "phone": r["phone"],
             "organiser": bool(r["organiser"])} for r in rows]


def ensure_first_organiser(db, address):
    address = validate.email(address)
    member = by_email(db, address)
    if member is None:
        add(db, {"email": address, "name": "Organiser", "organiser": True})
    elif not db.execute("SELECT 1 FROM members WHERE active AND organiser").fetchone():
        db.execute("UPDATE members SET active = 1, organiser = 1 WHERE id = ?", (member["id"],))


def _hash(secret):
    return hashlib.sha256(secret.encode()).hexdigest()


def _issue(db, kind, member_id, expires_at):
    secret = secrets.token_urlsafe(32)
    db.execute("INSERT INTO credentials VALUES (?, ?, ?, ?)", (_hash(secret), kind, member_id, expires_at))
    return secret


def _holder(db, kind, secret, now):
    """The active member holding this unexpired link or session, or None."""
    return db.execute(
        "SELECT m.* FROM credentials c JOIN members m ON m.id = c.member_id "
        "WHERE c.hash = ? AND c.kind = ? AND c.expires_at > ? AND m.active",
        (_hash(secret), kind, now),
    ).fetchone()


def request_login(db, data, now):
    """Says nothing about whether the address belongs to a member."""
    member = by_email(db, validate.email(data.get("email")))
    if member is None or not member["active"]:
        return
    token = _issue(db, "link", member["id"], now + LINK_LIFETIME)
    mail.to_member(
        db, member, "login", "Your login link",
        f"Use this link to log in. It works for seven days.\n\n{LOGIN_URL}{token}",
    )


def log_in(db, data, now):
    member = _holder(db, "link", validate.text(data.get("token"), "token"), now)
    if member is None:
        raise Refused(401, "That login link is not valid or has expired. Ask for a new one.")
    session = _issue(db, "session", member["id"], now + SESSION_LIFETIME)
    return {"session": session, "member_id": member["id"], "organiser": bool(member["organiser"])}


def authenticate(db, header, now):
    scheme, _, secret = (header or "").partition(" ")
    member = _holder(db, "session", secret.strip(), now) if scheme.lower() == "bearer" else None
    if member is None:
        raise Refused(401, "Please log in.")
    return member


def deactivate(db, member_id):
    """Switch the member off and end their sessions. Trips are handled by the caller."""
    member = get(db, member_id)
    others = db.execute("SELECT 1 FROM members WHERE active AND organiser AND id != ?", (member_id,))
    if member["organiser"] and not others.fetchone():
        raise Refused(409, "The club must keep at least one organiser.")
    db.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
    db.execute("DELETE FROM credentials WHERE member_id = ?", (member_id,))
    db.execute("DELETE FROM trip_contacts WHERE member_id = ?", (member_id,))
    return member
