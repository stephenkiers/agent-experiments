"""Members and logging in."""

import secrets
from datetime import timedelta

from . import clock, fields, mail, trips
from .errors import Refused

LINK_LIFETIME = timedelta(days=7)      # reusable until then
SESSION_LIFETIME = timedelta(days=90)


def ensure_first_organiser(work, address):
    address = address.strip().lower()
    if address and not work.one("SELECT 1 FROM members WHERE email = ?", address):
        work.run("INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, '', 1)",
                 address, address.split("@")[0])


def _issue(work, kind, member_id, lifetime):
    work.run("DELETE FROM credentials WHERE expires_at <= ?", clock.fmt(work.now))
    secret = secrets.token_urlsafe(32)
    work.run("INSERT INTO credentials (secret, kind, member_id, expires_at) VALUES (?, ?, ?, ?)",
             secret, kind, member_id, clock.fmt(work.now + lifetime))
    return secret


def _holder(work, kind, secret):
    return work.one(
        "SELECT m.* FROM credentials c JOIN members m ON m.id = c.member_id "
        "WHERE c.secret = ? AND c.kind = ? AND c.expires_at > ? AND m.active",
        secret, kind, clock.fmt(work.now))


def request_link(work, body):
    member = work.one("SELECT * FROM members WHERE email = ? AND active", fields.email(body))
    # The reply is the same either way, so it does not reveal who is a member.
    if member:
        mail.login(work, member, _issue(work, "link", member["id"], LINK_LIFETIME))
    return {}


def log_in(work, body):
    member = _holder(work, "link", fields.text(body, "token"))
    if not member:
        raise Refused(401, "That login link is not valid or has expired. Ask for a new one.")
    return {"session": _issue(work, "session", member["id"], SESSION_LIFETIME),
            "member_id": member["id"], "organiser": bool(member["organiser"])}


def for_session(work, session):
    member = _holder(work, "session", session)
    if not member:
        raise Refused(401, "Please log in.")
    return member


def add(work, body):
    """Add a member. Adding a removed member's email again brings them back."""
    address = fields.email(body)
    name = fields.text(body, "name")
    phone = fields.text(body, "phone", required=False)
    organiser = fields.flag(body, "organiser")
    existing = work.one("SELECT * FROM members WHERE email = ?", address)
    if existing and existing["active"]:
        raise Refused(409, "There is already a member with that email address.")
    if existing:
        work.run("UPDATE members SET name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
                 name, phone, organiser, existing["id"])
        return {"id": existing["id"]}
    cursor = work.run("INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
                      address, name, phone, organiser)
    return {"id": cursor.lastrowid}


def listing(work):
    return {"members": [
        {"id": m["id"], "email": m["email"], "name": m["name"], "phone": m["phone"],
         "organiser": bool(m["organiser"])}
        for m in work.all("SELECT * FROM members WHERE active ORDER BY name, id")]}


def get_active(work, member_id):
    member = None
    if type(member_id) is int and 0 < member_id < 2**63:
        member = work.one("SELECT * FROM members WHERE id = ? AND active", member_id)
    if not member:
        raise Refused(404, "There is no such member.")
    return member


def remove(work, member_id):
    """Switch a member off: log them out and free their places on future trips."""
    member = get_active(work, member_id)
    if member["organiser"] and not work.one(
            "SELECT 1 FROM members WHERE organiser AND active AND id != ?", member_id):
        raise Refused(409, "The club needs at least one organiser.")
    work.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    work.run("DELETE FROM credentials WHERE member_id = ?", member_id)
    work.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    freed = trips.release_all(work, member_id)
    if freed:
        mail.membership_ended(work, member, freed)
    return {}
