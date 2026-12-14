"""Who is in the club, and how they log in."""
import hashlib
import re
import secrets

from . import trips
from .errors import Refused
from .fields import boolean, text

HOUR = 3600
DAY = 24 * HOUR
LOGIN_REPLY = "If that address belongs to a member, we have emailed it a login link."


def email_key(email):
    """The form in which addresses are compared: no spaces, any case."""
    return "".join(email.split()).casefold()


def _email(value):
    address = "".join(value.split()) if isinstance(value, str) else ""
    if len(address) > 254 or not re.fullmatch(r"[^@,;<>]+@[^@,;<>]+", address):
        raise Refused("a valid email address is needed", 400)
    return address


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def get(unit, member_id):
    row = unit.one("SELECT * FROM members WHERE id=?", member_id)
    if row is None:
        raise Refused("no such member", 404)
    return row


def view(row):
    return {"id": row["id"], "email": row["email"], "name": row["name"], "phone": row["phone"],
            "organiser": bool(row["organiser"]), "active": bool(row["active"])}


def everyone(unit):
    return [view(row) for row in unit.all("SELECT * FROM members ORDER BY name COLLATE NOCASE")]


def ensure_first_organiser(unit, email):
    """Make sure the club has an organiser, using ORGANISER_EMAIL."""
    if unit.one("SELECT 1 FROM members WHERE organiser=1 AND active=1"):
        return
    address = _email(email)
    unit.run("INSERT INTO members (email, email_key, name, phone, organiser)"
             " VALUES (?,?,'Organiser','',1)"
             " ON CONFLICT(email_key) DO UPDATE SET organiser=1, active=1",
             address, email_key(address))


def add(unit, body):
    address = _email(body.get("email"))
    name = text(body, "name", required=True)
    phone = text(body, "phone")
    organiser = boolean(body, "organiser")
    existing = unit.one("SELECT * FROM members WHERE email_key=?", email_key(address))
    if existing is None:
        member_id = unit.run(
            "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?,?,?,?,?)",
            address, email_key(address), name, phone, organiser).lastrowid
    elif existing["active"]:
        raise Refused("there is already a member with that email address")
    else:  # someone coming back: same record, so their history stays with them
        member_id = existing["id"]
        unit.run("UPDATE members SET email=?, name=?, phone=?, organiser=?, active=1 WHERE id=?",
                 address, name, phone, organiser, member_id)
    unit.record("member_added", member_id=member_id, name=name, organiser=organiser,
                returning=existing is not None)
    return member_id


def _check_not_last_organiser(unit, member):
    if member["organiser"] and member["active"] and not unit.one(
            "SELECT 1 FROM members WHERE organiser=1 AND active=1 AND id<>?", member["id"]):
        raise Refused("the club must have at least one organiser")


def edit(unit, member_id, body):
    """Organisers can change anything; members only their own name and phone."""
    member = get(unit, member_id)
    if not unit.actor["organiser"]:
        if member["id"] != unit.actor["id"] or set(body) - {"name", "phone"}:
            raise Refused("you can only change your own name and phone number", 403)
    changes = {}
    if "name" in body:
        changes["name"] = text(body, "name", required=True)
    if "phone" in body:
        changes["phone"] = text(body, "phone")
    if "email" in body:
        changes["email"] = _email(body["email"])
        changes["email_key"] = email_key(changes["email"])
        if unit.one("SELECT 1 FROM members WHERE email_key=? AND id<>?",
                    changes["email_key"], member_id):
            raise Refused("there is already a member with that email address")
    if "organiser" in body:
        changes["organiser"] = boolean(body, "organiser")
        if not changes["organiser"]:
            _check_not_last_organiser(unit, member)
    changed = [key for key, value in changes.items() if value != member[key]]
    for key in changed:  # keys come from the fixed list above, never from the request
        unit.run(f"UPDATE members SET {key}=? WHERE id=?", changes[key], member_id)
    if "email_key" in changed:
        unit.run("DELETE FROM login_tokens WHERE member_id=?", member_id)
    if "organiser" in changed and not changes["organiser"]:
        unit.run("DELETE FROM contacts WHERE member_id=?", member_id)
    if changed:
        unit.record("member_changed", member_id=member_id, before={
            key: member[key] for key in changed if key != "email_key"})
    return view(get(unit, member_id))


def remove(unit, member_id):
    """Switch a member off. The record stays, so past trips still show them."""
    member = get(unit, member_id)
    if not member["active"]:
        return
    _check_not_last_organiser(unit, member)
    unit.run("UPDATE members SET active=0 WHERE id=?", member_id)
    for table in ("sessions", "login_tokens", "contacts"):
        unit.run(f"DELETE FROM {table} WHERE member_id=?", member_id)
    unit.run("UPDATE mail SET status='cancelled' WHERE member_id=? AND status='pending'",
             member_id)
    unit.record("member_removed", member_id=member_id, name=member["name"])
    trips.release_all(unit, member_id)


def request_login(unit, body):
    """Email a link if the address is a member's. The caller cannot tell which."""
    address = body.get("email")
    if not isinstance(address, str) or not address.strip() or len(address) > 320:
        raise Refused("an email address is needed", 400)
    key = email_key(address)
    unit.run("DELETE FROM login_requests WHERE at<=?", unit.now - HOUR)
    count = unit.one("SELECT COUNT(*) FROM login_requests WHERE email_key=?", key)[0]
    if count >= unit.settings.login_links_per_hour:
        return
    unit.run("INSERT INTO login_requests VALUES (?,?)", key, unit.now)
    member = unit.one("SELECT * FROM members WHERE email_key=? AND active=1", key)
    if member is None:
        return
    token = secrets.token_urlsafe(32)
    days = unit.settings.login_link_days
    unit.run("INSERT INTO login_tokens VALUES (?,?,?)",
             _hash(token), member["id"], unit.now + days * DAY)
    unit.mail("login", member["email"], {
        "name": member["name"], "days": days,
        "link": f"{unit.settings.site_url.rstrip('/')}/login?token={token}",
    }, member_id=member["id"])


def _find(unit, table, token):
    return unit.one(f"SELECT m.* FROM {table} t JOIN members m ON m.id=t.member_id"
                    " WHERE t.hash=? AND t.expires>? AND m.active=1", _hash(token), unit.now)


def log_in(unit, body):
    token = body.get("token")
    member = _find(unit, "login_tokens", token) if isinstance(token, str) else None
    if member is None:
        raise Refused("that link is not valid any more; ask for a new one", 401)
    session = secrets.token_urlsafe(32)
    unit.run("INSERT INTO sessions VALUES (?,?,?)",
             _hash(session), member["id"], unit.now + unit.settings.session_days * DAY)
    return {"session": session, "member_id": member["id"],
            "organiser": bool(member["organiser"])}


def authenticate(unit, session):
    member = _find(unit, "sessions", session) if session else None
    if member is None:
        raise Refused("please log in", 401)
    return member


def log_out(unit, session, everywhere):
    if everywhere:  # also kills emailed links, which a lost phone can still read
        unit.run("DELETE FROM sessions WHERE member_id=?", unit.actor["id"])
        unit.run("DELETE FROM login_tokens WHERE member_id=?", unit.actor["id"])
    else:
        unit.run("DELETE FROM sessions WHERE hash=?", _hash(session))
