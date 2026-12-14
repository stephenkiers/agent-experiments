"""Members, login links and sessions."""

import re
import secrets
from datetime import timedelta

from . import bookings, notices
from .context import Refused
from .settings import format_time, parse_time

LOGIN_LINK_DAYS = 7
SESSION_DAYS = 90
EMAIL = re.compile(r"[^@\s<>,;]+@[^@\s<>,;]+")


def clean_email(value):
    if not isinstance(value, str) or not EMAIL.fullmatch(value.strip()) or len(value) > 254:
        raise Refused(400, "A valid email address is needed.")
    return value.strip().lower()


def clean_line(value, what, required=True, limit=200):
    """One line of text: control characters and runs of spaces are collapsed."""
    if not isinstance(value, str):
        raise Refused(400, f"{what} must be text.")
    value = " ".join("".join(c if c.isprintable() else " " for c in value).split())
    if required and not value:
        raise Refused(400, f"{what} is needed.")
    if len(value) > limit:
        raise Refused(400, f"{what} is too long.")
    return value


def clean_flag(value, what):
    if not isinstance(value, bool):
        raise Refused(400, f"{what} must be true or false.")
    return value


def seed_first_organiser(ctx):
    # Only on an empty database: a first organiser who is later removed stays removed.
    if not ctx.one("SELECT 1 FROM members LIMIT 1"):
        email = ctx.settings.organiser_email
        ctx.run("INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, '', 1)",
                email, email.split("@")[0])


def get_active(ctx, member_id):
    member = ctx.one("SELECT * FROM members WHERE id = ? AND active", member_id)
    if not member:
        raise Refused(404, "No such member.")
    return member


def public(member):
    return {"id": member["id"], "email": member["email"], "name": member["name"],
            "phone": member["phone"], "organiser": bool(member["organiser"])}


def list_members(ctx):
    return [public(m) for m in ctx.all("SELECT * FROM members WHERE active ORDER BY name, id")]


def add(ctx, data):
    email = clean_email(data.get("email"))
    name = clean_line(data.get("name"), "Name")
    phone = clean_line(data.get("phone", ""), "Phone", required=False, limit=40)
    organiser = clean_flag(data.get("organiser", False), "organiser")
    existing = ctx.one("SELECT id, active FROM members WHERE email = ?", email)
    if existing and existing["active"]:
        raise Refused(409, "There is already a member with that email address.")
    if existing:    # rejoining: the old record comes back, with its history
        ctx.run("UPDATE members SET name = ?, phone = ?, organiser = ?, active = 1"
                " WHERE id = ?", name, phone, organiser, existing["id"])
        return existing["id"]
    return ctx.run("INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
                   email, name, phone, organiser).lastrowid


def _keep_an_organiser(ctx, member):
    if member["organiser"] and ctx.one(
            "SELECT COUNT(*) FROM members WHERE organiser AND active")[0] <= 1:
        raise Refused(409, "The club must keep at least one organiser.")


def update(ctx, actor, member_id, data):
    """Organisers may edit anyone; members may edit their own name and phone."""
    own_details = actor["id"] == member_id and not ({"email", "organiser"} & data.keys())
    if not (actor["organiser"] or own_details):
        raise Refused(403, "Only an organiser can do that.")
    member = get_active(ctx, member_id)
    changed = dict(member)
    if "name" in data:
        changed["name"] = clean_line(data["name"], "Name")
    if "phone" in data:
        changed["phone"] = clean_line(data["phone"], "Phone", required=False, limit=40)
    if "email" in data:
        changed["email"] = clean_email(data["email"])
        if ctx.one("SELECT 1 FROM members WHERE email = ? AND id != ?",
                   changed["email"], member_id):
            raise Refused(409, "That email address is already in use.")
        if changed["email"] != member["email"]:
            ctx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
    if "organiser" in data:
        changed["organiser"] = clean_flag(data["organiser"], "organiser")
        if not changed["organiser"]:
            _keep_an_organiser(ctx, member)
    ctx.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ? WHERE id = ?",
            changed["email"], changed["name"], changed["phone"], changed["organiser"],
            member_id)


def remove(ctx, member_id):
    member = get_active(ctx, member_id)
    _keep_an_organiser(ctx, member)
    ctx.run("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", member_id)
    ctx.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    ctx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
    ctx.run("DELETE FROM trip_contacts WHERE member_id = ?", member_id)
    bookings.release_all(ctx, member_id)


def request_login(ctx, data):
    """Send a link to a member. The caller cannot tell whether one was sent."""
    email = clean_email(data.get("email"))
    member = ctx.one("SELECT * FROM members WHERE email = ? AND active", email)
    if member:
        token = secrets.token_urlsafe(24)
        expires = ctx.now + timedelta(days=LOGIN_LINK_DAYS)
        ctx.run("INSERT INTO login_tokens VALUES (?, ?, ?)",
                token, member["id"], format_time(expires))
        notices.login_link(ctx, member, token, LOGIN_LINK_DAYS)


def _holder(ctx, table, column, value):
    """The active member holding an unexpired token or session, or None."""
    row = ctx.one(f"SELECT m.*, t.expires_at FROM {table} t JOIN members m ON m.id = t.member_id"
                  f" WHERE t.{column} = ? AND m.active", value)
    if row and ctx.now < parse_time(row["expires_at"]):
        return row
    return None


def log_in(ctx, data):
    token = data.get("token")
    member = isinstance(token, str) and _holder(ctx, "login_tokens", "token", token)
    if not member:
        raise Refused(401, "That login link is not valid or has expired. Ask for a new one.")
    session = secrets.token_urlsafe(32)
    ctx.run("INSERT INTO sessions VALUES (?, ?, ?)", session, member["id"],
            format_time(ctx.now + timedelta(days=SESSION_DAYS)))
    return {"session": session, "member_id": member["id"],
            "organiser": bool(member["organiser"])}


def authenticate(ctx, session):
    member = session and _holder(ctx, "sessions", "session", session)
    if not member:
        raise Refused(401, "Please log in.")
    return member
