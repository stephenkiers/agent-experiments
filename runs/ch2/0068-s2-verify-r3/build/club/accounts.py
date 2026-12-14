"""Members, login links and sessions."""

import hashlib
import secrets

from . import bookings, mail, validate
from .clock import HOUR
from .errors import Refused

LOGIN_LINK = "https://club.example/login?token="
LOGIN_LINK_LIFE = 7 * 24 * HOUR
SESSION_LIFE = 90 * 24 * HOUR


def _hash(secret):
    return hashlib.sha256(secret.encode()).hexdigest()


def ensure_first_organiser(ctx, address):
    if ctx.db.execute("SELECT 1 FROM members WHERE organiser AND active").fetchone():
        return
    if not address:
        raise SystemExit("Set ORGANISER_EMAIL: the club has no organiser yet.")
    ctx.db.execute(
        "INSERT INTO members (email, name, phone, organiser) VALUES (?, 'Organiser', '', 1) "
        "ON CONFLICT (email) DO UPDATE SET organiser = 1, active = 1",
        (address.strip().lower(),),
    )


def get_member(ctx, member_id):
    """An active member, or a refusal."""
    row = None
    if type(member_id) is int and 0 < member_id < 2**63:
        row = ctx.db.execute("SELECT * FROM members WHERE id = ? AND active", (member_id,)).fetchone()
    if row is None:
        raise Refused(404, "There is no such member")
    return row


def request_login(ctx, body):
    """Email a login link. The reply is the same for strangers, so it gives nothing away."""
    address = validate.email(body)
    member = ctx.db.execute("SELECT * FROM members WHERE email = ? AND active", (address,)).fetchone()
    if member:
        token = secrets.token_urlsafe(32)
        ctx.db.execute(
            "INSERT INTO login_tokens VALUES (?, ?, ?)", (_hash(token), member["id"], ctx.now + LOGIN_LINK_LIFE)
        )
        mail.queue(
            ctx, member["email"], "login", "Your login link",
            f"Hello {member['name']},\n\nUse this link to log in. It works for 7 days.\n\n{LOGIN_LINK}{token}",
        )
    return {"message": "If that address belongs to a member, a login link is on its way."}


def log_in(ctx, body):
    token = validate.text(body, "token")
    member = ctx.db.execute(
        "SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id "
        "WHERE t.hash = ? AND t.expires_at > ? AND m.active",
        (_hash(token), ctx.now),
    ).fetchone()
    if member is None:
        raise Refused(401, "That login link is not valid or has expired. Ask for a new one.")
    session = secrets.token_urlsafe(32)
    ctx.db.execute("INSERT INTO sessions VALUES (?, ?, ?)", (_hash(session), member["id"], ctx.now + SESSION_LIFE))
    return {"session": session, "member_id": member["id"], "organiser": bool(member["organiser"])}


def member_for_session(ctx, session):
    member = ctx.db.execute(
        "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
        "WHERE s.hash = ? AND s.expires_at > ? AND m.active",
        (_hash(session), ctx.now),
    ).fetchone()
    if member is None:
        raise Refused(401, "Please log in")
    return member


def list_members(ctx):
    rows = ctx.db.execute("SELECT * FROM members WHERE active ORDER BY name COLLATE NOCASE, id")
    return {
        "members": [
            {"id": r["id"], "email": r["email"], "name": r["name"], "phone": r["phone"],
             "organiser": bool(r["organiser"])}
            for r in rows
        ]
    }


def add_member(ctx, body):
    """Add a member. A removed member who comes back gets their old record, and history, again."""
    address = validate.email(body)
    name = validate.text(body, "name")
    phone = validate.text(body, "phone", required=False, limit=40)
    organiser = validate.flag(body, "organiser")
    existing = ctx.db.execute("SELECT * FROM members WHERE email = ?", (address,)).fetchone()
    if existing and existing["active"]:
        raise Refused(409, "There is already a member with that email address")
    if existing:
        ctx.db.execute(
            "UPDATE members SET name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
            (name, phone, organiser, existing["id"]),
        )
        return {"id": existing["id"]}
    cursor = ctx.db.execute(
        "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)", (address, name, phone, organiser)
    )
    return {"id": cursor.lastrowid}


def edit_member(ctx, member_id, body):
    member = get_member(ctx, member_id)
    name = validate.text(body, "name") if "name" in body else member["name"]
    phone = validate.text(body, "phone", required=False, limit=40) if "phone" in body else member["phone"]
    ctx.db.execute("UPDATE members SET name = ?, phone = ? WHERE id = ?", (name, phone, member_id))
    return {}


def remove_member(ctx, member_id):
    member = get_member(ctx, member_id)
    others = ctx.db.execute("SELECT 1 FROM members WHERE organiser AND active AND id != ?", (member_id,))
    if member["organiser"] and not others.fetchone():
        raise Refused(409, "This is the only organiser. Add another before removing them.")
    bookings.release_all(ctx, member_id)
    ctx.db.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
    for table in ("sessions", "login_tokens", "trip_contacts"):
        ctx.db.execute(f"DELETE FROM {table} WHERE member_id = ?", (member_id,))
    return {}
