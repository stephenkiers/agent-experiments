"""Members, and logging in."""

import hashlib
import secrets
import sqlite3
from datetime import timedelta

from . import bookings, mail
from .config import format_time
from .errors import Refused
from .fields import boolean, text

LOGIN_LINK_LIFE = timedelta(days=7)
SESSION_LIFE = timedelta(days=90)


def email_key(email):
    """Addresses are the same if they match ignoring case and spaces."""
    return "".join(email.split()).casefold()


def _email(value):
    address = "".join(text(value, "email", max_length=254).split())
    local, at, domain = address.partition("@")
    if not (local and at and domain) or "@" in domain or set(address) & set(",;<>"):
        raise Refused(400, "That does not look like an email address")
    return address


def public(member):
    """A member as organisers (and the member themselves) see them."""
    return {
        "id": member["id"],
        "email": member["email"],
        "name": member["name"],
        "phone": member["phone"],
        "organiser": bool(member["organiser"]),
    }


def list_all(ctx):
    rows = ctx.all("SELECT * FROM members WHERE active = 1 ORDER BY name COLLATE NOCASE, id")
    return [public(row) for row in rows]


def add(ctx, body):
    email = _email(body.get("email"))
    name = text(body.get("name"), "name")
    phone = text(body.get("phone", ""), "phone", required=False, max_length=40)
    organiser = boolean(body.get("organiser", False), "organiser")

    old = ctx.one("SELECT * FROM members WHERE email_key = ?", email_key(email))
    if old is None:
        return ctx.run(
            "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?, ?, ?, ?, ?)",
            email, email_key(email), name, phone, organiser,
        ).lastrowid
    if old["active"]:
        raise Refused(409, "There is already a member with that email address")
    # Someone coming back gets their old record, so past trips stay attached to them.
    ctx.run(
        "UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
        email, name, phone, organiser, old["id"],
    )
    return old["id"]


def _require_another_organiser(ctx, member):
    others = ctx.one(
        "SELECT COUNT(*) FROM members WHERE organiser = 1 AND active = 1 AND id != ?", member["id"]
    )[0]
    if member["organiser"] and not others:
        raise Refused(409, "The club needs at least one organiser")


def update(ctx, actor, member_id, body):
    """Organisers can change anyone; members can correct their own name and phone."""
    if not actor["organiser"] and member_id != actor["id"]:
        raise Refused(403, "Only an organiser can change someone else's details")
    member = ctx.member(member_id)
    allowed = {"name", "phone"} | ({"email", "organiser"} if actor["organiser"] else set())
    refused = set(body) - allowed
    if refused:
        raise Refused(
            400 if actor["organiser"] else 403,
            f"You cannot change: {', '.join(sorted(refused))}",
        )

    changes = {}
    if "name" in body:
        changes["name"] = text(body["name"], "name")
    if "phone" in body:
        changes["phone"] = text(body["phone"], "phone", required=False, max_length=40)
    if "organiser" in body:
        changes["organiser"] = boolean(body["organiser"], "organiser")
        if not changes["organiser"]:
            _require_another_organiser(ctx, member)
    if "email" in body:
        changes["email"] = _email(body["email"])
        changes["email_key"] = email_key(changes["email"])
        if changes["email_key"] != member["email_key"]:
            # Links already sent to the old address must stop working.
            ctx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)

    if changes:
        columns = ", ".join(f"{column} = ?" for column in changes)  # fixed names from above
        try:
            ctx.run(f"UPDATE members SET {columns} WHERE id = ?", *changes.values(), member_id)
        except sqlite3.IntegrityError:
            raise Refused(409, "There is already a member with that email address") from None


def remove(ctx, member_id):
    """Switch a member off. Their past trips are kept; their future places are passed on."""
    member = ctx.member(member_id)
    _require_another_organiser(ctx, member)
    ctx.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    ctx.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    ctx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
    bookings.release_all(ctx, member_id)


def ensure_first_organiser(ctx, email):
    """Make sure the club is never without an organiser who can log in."""
    if ctx.one("SELECT 1 FROM members WHERE organiser = 1 AND active = 1"):
        return
    address = _email(email)
    ctx.run(
        "INSERT INTO members (email, email_key, name, organiser) VALUES (?, ?, 'Organiser', 1) "
        "ON CONFLICT (email_key) DO UPDATE SET organiser = 1, active = 1",
        address, email_key(address),
    )


# Logging in. Only hashes of tokens are stored, so a copy of the database logs nobody in.

def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def _issue(ctx, table, member_id, life):
    token = secrets.token_urlsafe(32)
    ctx.run(f"DELETE FROM {table} WHERE expires_at <= ?", ctx.now_text)
    ctx.run(
        f"INSERT INTO {table} (token_hash, member_id, expires_at) VALUES (?, ?, ?)",
        _hash(token), member_id, format_time(ctx.now + life),
    )
    return token


def _holder(ctx, table, token):
    return ctx.one(
        f"SELECT m.* FROM {table} t JOIN members m ON m.id = t.member_id "
        "WHERE t.token_hash = ? AND t.expires_at > ? AND m.active = 1",
        _hash(token), ctx.now_text,
    )


def request_login(ctx, body):
    """Email a link if the address is a member's. The reply never says whether it was."""
    address = text(body.get("email"), "email", max_length=254)
    member = ctx.one(
        "SELECT * FROM members WHERE email_key = ? AND active = 1", email_key(address)
    )
    if member:
        mail.login(ctx, member, _issue(ctx, "login_tokens", member["id"], LOGIN_LINK_LIFE))


def log_in(ctx, body):
    member = _holder(ctx, "login_tokens", text(body.get("token"), "token"))
    if member is None:
        raise Refused(401, "That login link is not valid or has expired. Please ask for a new one")
    return {
        "session": _issue(ctx, "sessions", member["id"], SESSION_LIFE),
        "member_id": member["id"],
        "organiser": bool(member["organiser"]),
    }


def from_session(ctx, session):
    member = _holder(ctx, "sessions", session) if session else None
    if member is None:
        raise Refused(401, "Please log in")
    return member
