"""Members, login links and sessions."""

import hashlib
import secrets
from datetime import timedelta

from . import clock, fields, mail, trips
from .errors import Refused

LOGIN_URL = "https://club.example/login"


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def find(ctx, member_id):
    """The active member with this id, or refuse."""
    row = None
    if type(member_id) is int and 0 < member_id < 2 ** 62:
        row = ctx.db.execute(
            "SELECT * FROM members WHERE id = ? AND active = 1", (member_id,)).fetchone()
    if row is None:
        raise Refused(404, "There is no such member.")
    return row


def seed_first_organiser(ctx, address):
    """On the very first start, create the organiser named by ORGANISER_EMAIL."""
    if ctx.db.execute("SELECT 1 FROM members").fetchone():
        return
    if not address:
        raise ValueError("Set ORGANISER_EMAIL to the first organiser's address.")
    try:
        address = fields.email({"email": address})
    except Refused:
        raise ValueError("ORGANISER_EMAIL is not a valid email address.")
    words = address.split("@")[0].replace(".", " ").replace("_", " ").replace("-", " ").split()
    name = " ".join(w.capitalize() for w in words) or "Organiser"
    ctx.db.execute(
        "INSERT INTO members (email, email_key, name, phone, organiser, added_at)"
        " VALUES (?, ?, ?, '', 1, ?)",
        (address, fields.email_key(address), name, clock.iso(ctx.now)),
    )


# --- logging in ---

def request_link(ctx, body):
    """Email a login link. The reply never shows whether the address is a member's."""
    address = fields.email(body)
    key = fields.email_key(address)
    hour_ago = clock.iso(ctx.now - timedelta(hours=1))
    ctx.db.execute("DELETE FROM login_requests WHERE at <= ?", (hour_ago,))
    recent = ctx.db.execute(
        "SELECT COUNT(*) FROM login_requests WHERE email_key = ?", (key,)).fetchone()[0]
    if recent < ctx.config.login_links_per_hour:
        ctx.db.execute("INSERT INTO login_requests VALUES (?, ?)", (key, clock.iso(ctx.now)))
        member = ctx.db.execute(
            "SELECT * FROM members WHERE email_key = ? AND active = 1", (key,)).fetchone()
        if member:
            token = secrets.token_urlsafe(32)
            expires = ctx.now + timedelta(days=ctx.config.login_link_days)
            ctx.db.execute("INSERT INTO login_tokens VALUES (?, ?, ?)",
                           (_hash(token), member["id"], clock.iso(expires)))
            mail.queue(ctx, "login", member["email"], {
                "name": member["name"],
                "link": f"{LOGIN_URL}?token={token}",
                "days": ctx.config.login_link_days,
            }, member_id=member["id"])
    return 200, {"message": "If that address belongs to a member, a login link is on its way."}


def log_in(ctx, body):
    token = body.get("token")
    row = None
    if isinstance(token, str):
        row = ctx.db.execute(
            "SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id"
            " WHERE t.hash = ? AND t.expires_at > ? AND m.active = 1",
            (_hash(token), clock.iso(ctx.now))).fetchone()
    if row is None:
        raise Refused(401, "That login link is not valid or has expired. Please ask for a new one.")
    session = secrets.token_urlsafe(32)
    expires = ctx.now + timedelta(days=ctx.config.session_days)
    ctx.db.execute("INSERT INTO sessions VALUES (?, ?, ?)",
                   (_hash(session), row["id"], clock.iso(expires)))
    return 200, {"session": session, "member_id": row["id"], "organiser": bool(row["organiser"])}


def authenticate(ctx, authorization):
    """Set ctx.user from an 'Authorization: Bearer <session>' header, or refuse."""
    scheme, _, session = (authorization or "").partition(" ")
    if scheme.lower() == "bearer" and session.strip():
        ctx.session_hash = _hash(session.strip())
        ctx.user = ctx.db.execute(
            "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id"
            " WHERE s.hash = ? AND s.expires_at > ? AND m.active = 1",
            (ctx.session_hash, clock.iso(ctx.now))).fetchone()
    if ctx.user is None:
        raise Refused(401, "Please log in.")


def log_out(ctx, body):
    ctx.db.execute("DELETE FROM sessions WHERE hash = ?", (ctx.session_hash,))
    return 200, {}


def log_out_everywhere(ctx, body):
    _end_access(ctx, ctx.user["id"])
    return 200, {}


def _end_access(ctx, member_id):
    # Login links too: they can be reused, and sit in the inbox of a lost phone.
    ctx.db.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))
    ctx.db.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))


# --- managing members (organisers) ---

def add(ctx, body):
    address = fields.email(body)
    name = fields.text(body, "name", max_length=100)
    phone = fields.text(body, "phone", required=False, max_length=40)
    organiser = int(fields.flag(body, "organiser"))
    key = fields.email_key(address)
    existing = ctx.db.execute("SELECT * FROM members WHERE email_key = ?", (key,)).fetchone()
    if existing and existing["active"]:
        raise Refused(409, "There is already a member with that email address.")
    if existing:
        member_id, action = existing["id"], "member_readded"
        ctx.db.execute(
            "UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1"
            " WHERE id = ?", (address, name, phone, organiser, member_id))
    else:
        action = "member_added"
        member_id = ctx.db.execute(
            "INSERT INTO members (email, email_key, name, phone, organiser, added_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (address, key, name, phone, organiser, clock.iso(ctx.now))).lastrowid
    ctx.record(action, member_id=member_id, organiser=bool(organiser))
    return 201, {"id": member_id}


def remove(ctx, body, member_id):
    member = find(ctx, member_id)
    if member["organiser"]:
        others = ctx.db.execute(
            "SELECT COUNT(*) FROM members WHERE organiser = 1 AND active = 1 AND id != ?",
            (member_id,)).fetchone()[0]
        if not others:
            raise Refused(409, "The club must have at least one organiser.")
    ctx.db.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
    _end_access(ctx, member_id)
    ctx.db.execute(
        "DELETE FROM mail WHERE member_id = ? AND sent_at IS NULL AND gave_up = 0", (member_id,))
    ctx.record("member_removed", member_id=member_id)
    trips.release_member(ctx, member)
    return 200, {}


def listing(ctx, body):
    rows = ctx.db.execute("SELECT * FROM members ORDER BY name COLLATE NOCASE, id")
    return 200, {"members": [{
        "id": r["id"], "name": r["name"], "email": r["email"], "phone": r["phone"],
        "organiser": bool(r["organiser"]), "active": bool(r["active"]),
    } for r in rows]}
