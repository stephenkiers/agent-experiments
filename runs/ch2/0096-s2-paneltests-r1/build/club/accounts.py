"""Members, organisers and logging in."""

import hashlib
import secrets

from . import bookings, wording
from .context import display_name
from .errors import Refused
from .fields import email, email_key, line

LINK = "https://club.example/login?token="
LINK_LIFE = 7 * 86400
SESSION_LIFE = 90 * 86400
LINKS_PER_HOUR = 3


def digest(secret):
    return hashlib.sha256(secret.encode()).hexdigest()


# -- logging in ----------------------------------------------------------
def request_link(ctx, address):
    """Says nothing either way, so nobody can find out who is a member."""
    if not isinstance(address, str):
        raise Refused("Give an email address.", 400)
    key = email_key(address)
    if not key or len(key) > 254:
        return
    ctx.db.run("DELETE FROM login_requests WHERE at <= ?", ctx.now - 3600)
    recent = ctx.db.one("SELECT COUNT(*) FROM login_requests WHERE email_key = ?", key)[0]
    if recent >= LINKS_PER_HOUR:
        return
    ctx.db.run("INSERT INTO login_requests VALUES (?, ?)", key, ctx.now)
    member = ctx.db.one("SELECT * FROM members WHERE email_key = ? AND active = 1", key)
    if not member:
        return
    token = secrets.token_urlsafe(32)
    ctx.db.run("INSERT INTO login_tokens VALUES (?, ?, ?)",
               digest(token), member["id"], ctx.now + LINK_LIFE)
    subject, body = wording.render("login", name=display_name(member), link=LINK + token)
    ctx.queue("login", member["email"], subject, body,
              member_id=member["id"], token_hash=digest(token))


def log_in(ctx, token):
    row = isinstance(token, str) and ctx.db.one(
        "SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id "
        "WHERE t.token_hash = ? AND t.expires_at > ? AND m.active = 1", digest(token), ctx.now)
    if not row:
        raise Refused("This login link doesn't work any more. Ask for a new one.", 401)
    session = secrets.token_urlsafe(32)
    ctx.db.run("INSERT INTO sessions VALUES (?, ?, ?)",
               digest(session), row["id"], ctx.now + SESSION_LIFE)
    return {"session": session, "member_id": row["id"], "organiser": bool(row["organiser"])}


def session_member(ctx, session):
    return ctx.db.one(
        "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
        "WHERE s.token_hash = ? AND s.expires_at > ? AND m.active = 1", digest(session), ctx.now)


def log_out(ctx, session, everywhere):
    if not everywhere:
        ctx.db.run("DELETE FROM sessions WHERE token_hash = ?", digest(session))
    else:  # a lost phone may hold unused links too
        _end_logins(ctx, ctx.actor["id"])


def _end_logins(ctx, member_id):
    ctx.db.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    ctx.db.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)


# -- members -------------------------------------------------------------
def create_first_organiser(ctx, address):
    ctx.db.run("INSERT INTO members (email, email_key, name, phone, organiser) "
               "VALUES (?, ?, '', '', 1)", address, email_key(address))


def _flag(value):
    if not isinstance(value, bool):
        raise Refused("organiser must be true or false.", 400)
    return int(value)


def _name(value):
    return line(value, "The name", required=True)


def _phone(value):
    return line(value, "The phone number", limit=50)


def add_member(ctx, body):
    address = email(body.get("email"))
    values = (address, _name(body.get("name")), _phone(body.get("phone")),
              _flag(body.get("organiser", False)))
    old = ctx.db.one("SELECT * FROM members WHERE email_key = ?", email_key(address))
    if old and old["active"]:
        raise Refused("There is already a member with that email address.")
    if old:  # someone coming back: the same record, with its history
        ctx.db.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, "
                   "active = 1 WHERE id = ?", *values, old["id"])
        member_id = old["id"]
    else:
        member_id = ctx.db.run(
            "INSERT INTO members (email, name, phone, organiser, email_key) "
            "VALUES (?, ?, ?, ?, ?)", *values, email_key(address)).lastrowid
    ctx.record("member_readded" if old else "member_added", member_id, organiser=bool(values[3]))
    return member_id


def _keep_an_organiser(ctx, member):
    others = ctx.db.one("SELECT COUNT(*) FROM members WHERE active = 1 AND organiser = 1 "
                        "AND id != ?", member["id"])[0]
    if member["organiser"] and not others:
        raise Refused("The club must have at least one organiser.")


def update_member(ctx, member_id, body):
    old = ctx.member(member_id)
    if not old["active"]:
        raise Refused("That person is no longer a member.")
    values = {}
    if "name" in body:
        values["name"] = _name(body["name"])
    if "phone" in body:
        values["phone"] = _phone(body["phone"])
    if "organiser" in body:
        values["organiser"] = _flag(body["organiser"])
    if "email" in body:
        values["email"] = email(body["email"])
        key = email_key(values["email"])
        if ctx.db.one("SELECT 1 FROM members WHERE email_key = ? AND id != ?", key, member_id):
            raise Refused("Another member record already has that email address.")
        values["email_key"] = key
    values = {name: value for name, value in values.items() if value != old[name]}
    if not values:
        return
    if values.get("organiser") == 0:
        _keep_an_organiser(ctx, old)
        ctx.db.run("DELETE FROM trip_contacts WHERE member_id = ?", member_id)
    for name, value in values.items():
        ctx.db.run(f"UPDATE members SET {name} = ? WHERE id = ?", value, member_id)
    if "email_key" in values:  # whoever has the old address must not get in
        _end_logins(ctx, member_id)
    if "email" in values:  # anything still unsent follows the member
        ctx.db.run("UPDATE mail SET address = ? WHERE member_id = ? AND kind != 'login'",
                   values["email"], member_id)
    ctx.record("member_changed", member_id,
               **{name: [old[name], value] for name, value in values.items()
                  if name != "email_key"})


def remove_member(ctx, member_id):
    """Switch a member off. Past trips keep them; future places are passed on."""
    member = ctx.member(member_id)
    if not member["active"]:
        return
    _keep_an_organiser(ctx, member)
    ctx.db.run("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", member_id)
    ctx.db.run("DELETE FROM trip_contacts WHERE member_id = ?", member_id)
    _end_logins(ctx, member_id)
    ctx.db.run("DELETE FROM mail WHERE member_id = ?", member_id)
    ctx.record("member_removed", member_id)
    for trip in ctx.db.all("SELECT * FROM trips WHERE starts_at > ? AND cancelled = 0", ctx.now):
        booking = bookings.booking_of(ctx, trip["id"], member_id)
        if booking:
            ctx.record("dropout", member_id, trip["id"], was=booking["status"], removed=True)
            bookings.remove_booking(ctx, trip, booking, "removed")


def everyone(ctx):
    return [{"id": m["id"], "email": m["email"], "name": m["name"], "phone": m["phone"],
             "organiser": bool(m["organiser"]), "active": bool(m["active"])}
            for m in ctx.db.all("SELECT * FROM members ORDER BY id")]
