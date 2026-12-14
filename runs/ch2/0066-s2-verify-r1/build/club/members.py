"""Members, login links and sessions."""

import hashlib
import secrets
from datetime import timedelta

from . import bookings, clock, notices
from .errors import Refused

LOGIN_LINK_LIFE = timedelta(days=7)
SESSION_LIFE = timedelta(days=90)


def _hash(secret):
    """Only hashes of tokens are stored, so a copy of the database can't log in."""
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def clean_email(value):
    email = value.strip().lower() if isinstance(value, str) else ""
    local, at, domain = email.partition("@")
    if not (local and at and domain) or len(email) > 254 or any(c.isspace() for c in email):
        raise Refused(400, "That is not an email address")
    return email


def clean_text(value, field, required=True):
    if value is None and not required:
        return ""
    if not isinstance(value, str) or len(value.strip()) > 200 or (required and not value.strip()):
        raise Refused(400, f"'{field}' must be text of up to 200 characters")
    return " ".join(value.split())


def ensure_first_organiser(ctx, email):
    email = clean_email(email)
    if not ctx.one("SELECT 1 FROM members WHERE email = ?", email):
        ctx.run("INSERT INTO members (email, name, phone, organiser) VALUES (?, 'Organiser', '', 1)",
                email)


def get_active(ctx, member_id):
    member = None
    if type(member_id) is int and 0 < member_id < 2**62:
        member = ctx.one("SELECT * FROM members WHERE id = ? AND active = 1", member_id)
    if member is None:
        raise Refused(404, "No such member")
    return member


def add(ctx, data):
    """Add a member. Re-adding a removed email switches the old record back on."""
    email = clean_email(data.get("email"))
    name = clean_text(data.get("name"), "name")
    phone = clean_text(data.get("phone"), "phone", required=False)
    organiser = data.get("organiser", False)
    if type(organiser) is not bool:
        raise Refused(400, "'organiser' must be true or false")

    existing = ctx.one("SELECT * FROM members WHERE email = ?", email)
    if existing is None:
        return ctx.run("INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
                       email, name, phone, organiser).lastrowid
    if existing["active"]:
        raise Refused(409, "There is already a member with that email address")
    ctx.run("UPDATE members SET name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
            name, phone, organiser, existing["id"])
    return existing["id"]


def update(ctx, member_id, data):
    member = get_active(ctx, member_id)
    name = clean_text(data.get("name", member["name"]), "name")
    phone = clean_text(data.get("phone", member["phone"]), "phone", required=False)
    ctx.run("UPDATE members SET name = ?, phone = ? WHERE id = ?", name, phone, member_id)


def remove(ctx, actor, member_id):
    member = get_active(ctx, member_id)
    if member["id"] == actor["id"]:
        # This also means there is always at least one organiser left.
        raise Refused(409, "You can't remove yourself; ask another organiser")
    ctx.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    for table in ("sessions", "login_tokens", "contacts"):
        ctx.run(f"DELETE FROM {table} WHERE member_id = ?", member_id)
    left = bookings.release_all_future(ctx, member_id)
    if left:
        notices.membership_ended(ctx, member, left)


def listing(ctx):
    return [{"id": m["id"], "email": m["email"], "name": m["name"], "phone": m["phone"],
             "organiser": bool(m["organiser"])}
            for m in ctx.all("SELECT * FROM members WHERE active = 1 ORDER BY name, id")]


def request_login(ctx, data):
    """Says nothing about whether the address belongs to a member."""
    email = clean_email(data.get("email"))
    member = ctx.one("SELECT * FROM members WHERE email = ? AND active = 1", email)
    if member:
        token = secrets.token_urlsafe(24)
        ctx.run("INSERT INTO login_tokens VALUES (?, ?, ?)",
                _hash(token), member["id"], clock.format(ctx.now + LOGIN_LINK_LIFE))
        notices.login_link(ctx, member, token)


def _holder(ctx, table, secret):
    return ctx.one(
        f"SELECT m.* FROM {table} t JOIN members m ON m.id = t.member_id "
        "WHERE t.hash = ? AND t.expires > ? AND m.active = 1",
        _hash(secret), clock.format(ctx.now))


def log_in(ctx, data):
    token = data.get("token")
    member = _holder(ctx, "login_tokens", token) if isinstance(token, str) else None
    if member is None:
        raise Refused(401, "That login link is not valid or has expired")
    session = secrets.token_urlsafe(32)
    ctx.run("INSERT INTO sessions VALUES (?, ?, ?)",
            _hash(session), member["id"], clock.format(ctx.now + SESSION_LIFE))
    return {"session": session, "member_id": member["id"], "organiser": bool(member["organiser"])}


def for_session(ctx, session):
    member = _holder(ctx, "sessions", session) if session else None
    if member is None:
        raise Refused(401, "Please log in")
    return member
