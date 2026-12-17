"""Members and logging in."""
import hashlib
import secrets
from datetime import timedelta

from . import bookings, clock, fields, mail
from .errors import Refused

LOGIN_LINK = "https://club.example/login?token="
LIFETIME = {"login": timedelta(days=7), "session": timedelta(days=90)}


def get_member(ctx, member_id):
    """An active member."""
    row = ctx.db.execute("SELECT * FROM members WHERE id = ? AND active = 1",
                         (member_id,)).fetchone()
    if row is None:
        raise Refused(404, "There is no such member.")
    return row


def by_email(ctx, email):
    return ctx.db.execute("SELECT * FROM members WHERE email = ?", (email,)).fetchone()


def ensure_first_organiser(db, email):
    db.execute("INSERT OR IGNORE INTO members (email, name, phone, organiser) "
               "VALUES (?, 'Organiser', '', 1)", (email,))


def _digest(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def _issue(ctx, kind, member_id):
    token = secrets.token_urlsafe(32)
    ctx.db.execute("INSERT INTO credentials VALUES (?, ?, ?, ?)",
                   (_digest(token), kind, member_id, clock.iso(ctx.now + LIFETIME[kind])))
    return token


def member_for(ctx, kind, token):
    """The active member a token belongs to, or None if it is no good."""
    return ctx.db.execute(
        "SELECT m.* FROM credentials c JOIN members m ON m.id = c.member_id "
        "WHERE c.hash = ? AND c.kind = ? AND c.expires_at > ? AND m.active = 1",
        (_digest(token), kind, clock.iso(ctx.now))).fetchone()


def request_login(ctx, body):
    member = by_email(ctx, fields.email(body))
    # The reply is the same for strangers, so it does not reveal who is a member.
    if member and member["active"]:
        link = LOGIN_LINK + _issue(ctx, "login", member["id"])
        mail.send(ctx.db, member["email"], "login", "Your log-in link",
                  f"Hello {member['name']},\n\nUse this link to log in:\n\n{link}\n\n"
                  "It works for seven days.\n")


def log_in(ctx, body):
    token = body.get("token")
    member = member_for(ctx, "login", token) if isinstance(token, str) else None
    if member is None:
        raise Refused(401, "That log-in link is not valid or has expired. Please ask for a new one.")
    return {"session": _issue(ctx, "session", member["id"]),
            "member_id": member["id"], "organiser": bool(member["organiser"])}


def add(ctx, body):
    email = fields.email(body)
    details = (fields.text(body, "name"), fields.text(body, "phone", 50, required=False),
               fields.flag(body, "organiser"))
    existing = by_email(ctx, email)
    if existing is None:
        return ctx.db.execute(
            "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
            (email, *details)).lastrowid
    if existing["active"]:
        raise Refused(409, "There is already a member with that email address.")
    # Someone coming back keeps their old record, and so their trip history.
    ctx.db.execute("UPDATE members SET name = ?, phone = ?, organiser = ?, active = 1 "
                   "WHERE id = ?", (*details, existing["id"]))
    return existing["id"]


def _require_another_organiser(ctx, member):
    if member["organiser"] and ctx.db.execute(
            "SELECT COUNT(*) FROM members WHERE organiser = 1 AND active = 1").fetchone()[0] == 1:
        raise Refused(409, "The club must keep at least one organiser.")


def update(ctx, member_id, body):
    member = get_member(ctx, member_id)
    name = fields.text(body, "name") if "name" in body else member["name"]
    phone = (fields.text(body, "phone", 50, required=False)
             if "phone" in body else member["phone"])
    organiser = fields.flag(body, "organiser") if "organiser" in body else member["organiser"]
    if not organiser:
        _require_another_organiser(ctx, member)
        ctx.db.execute("DELETE FROM contacts WHERE member_id = ?", (member_id,))
    ctx.db.execute("UPDATE members SET name = ?, phone = ?, organiser = ? WHERE id = ?",
                   (name, phone, organiser, member_id))


def remove(ctx, member_id):
    """Switch a member off: log them out and pass on their places on future trips."""
    member = get_member(ctx, member_id)
    _require_another_organiser(ctx, member)
    ctx.db.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
    ctx.db.execute("DELETE FROM credentials WHERE member_id = ?", (member_id,))
    ctx.db.execute("DELETE FROM contacts WHERE member_id = ?", (member_id,))
    upcoming = ctx.db.execute(
        "SELECT b.id, b.trip_id FROM bookings b JOIN trips t ON t.id = b.trip_id "
        "WHERE b.member_id = ? AND t.cancelled = 0 AND t.starts_at > ?",
        (member_id, clock.iso(ctx.now))).fetchall()
    for booking in upcoming:
        free = bookings.free_places(ctx, booking["trip_id"])
        ctx.db.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
        bookings.settle(ctx, booking["trip_id"], free)
