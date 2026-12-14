"""Members, login links and sessions."""
import hashlib
import secrets
from datetime import timedelta

from . import bookings, clock, fields, mail
from .errors import Refused

LINK_LIFETIME = timedelta(days=7)
SESSION_LIFETIME = timedelta(days=90)


def get(ctx, member_id, include_removed=False):
    member = None
    if type(member_id) is int and 0 < member_id < 2**62:
        member = ctx.one("SELECT * FROM members WHERE id = ?", member_id)
    if member is None or not (member["active"] or include_removed):
        raise Refused(404, "There is no such member.")
    return member


def _by_email(ctx, address):
    return ctx.one("SELECT * FROM members WHERE email_key = ?", address.lower())


def ensure_first_organiser(ctx, address):
    """On the very first start, create the organiser named in the environment."""
    if ctx.one("SELECT 1 FROM members"):
        return
    try:
        address = fields.email(address)
    except Refused:
        raise ValueError("set ORGANISER_EMAIL to the first organiser's email address") from None
    ctx.run("INSERT INTO members (email, email_key, name, phone, organiser) "
            "VALUES (?, ?, 'Organiser', '', 1)", address, address.lower())
    ctx.run("INSERT INTO settings (name, value) VALUES ('first_organiser', ?)", address)


def add(ctx, body):
    address = fields.email(body.get("email"))
    name = fields.text(body.get("name"), "name")
    phone = fields.text(body.get("phone"), "phone number", 50)
    organiser = body.get("organiser", False)
    if type(organiser) is not bool:
        raise Refused(400, "organiser must be true or false.")

    existing = _by_email(ctx, address)
    if existing and existing["active"]:
        raise Refused(409, "A member with that email address already exists.")
    if existing:  # switch the old record back on, keeping its history
        ctx.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1 "
                "WHERE id = ?", address, name, phone, organiser, existing["id"])
        return existing["id"]
    return ctx.run("INSERT INTO members (email, email_key, name, phone, organiser) "
                   "VALUES (?, ?, ?, ?, ?)",
                   address, address.lower(), name, phone, organiser).lastrowid


def listing(ctx):
    rows = ctx.all("SELECT * FROM members WHERE active = 1 ORDER BY name COLLATE NOCASE, id")
    return [{"id": m["id"], "name": m["name"], "email": m["email"], "phone": m["phone"],
             "organiser": bool(m["organiser"])} for m in rows]


def remove(ctx, member_id):
    member = get(ctx, member_id, include_removed=True)
    if not member["active"]:
        return  # already done, for example by a double click
    if member["organiser"] and ctx.one(
            "SELECT COUNT(*) FROM members WHERE organiser = 1 AND active = 1")[0] == 1:
        raise Refused(409, "The last organiser can't be removed.")
    ctx.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    ctx.run("DELETE FROM credentials WHERE member_id = ?", member_id)
    # Past trips keep their record of contacts; live ones must not.
    ctx.run("DELETE FROM contacts WHERE member_id = ? AND trip_id IN "
            "(SELECT id FROM trips WHERE starts_at > ?)", member_id, clock.show(ctx.now))
    bookings.release_all(ctx, member)


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def _issue(ctx, kind, member_id, lifetime):
    secret = secrets.token_urlsafe(32)
    ctx.run("DELETE FROM credentials WHERE expires_at <= ?", clock.show(ctx.now))
    ctx.run("INSERT INTO credentials (hash, kind, member_id, expires_at) VALUES (?, ?, ?, ?)",
            _hash(secret), kind, member_id, clock.show(ctx.now + lifetime))
    return secret


def _holder(ctx, kind, secret):
    """The current member holding this unexpired link or session, or None."""
    if not isinstance(secret, str) or not secret:
        return None
    return ctx.one(
        "SELECT m.* FROM credentials c JOIN members m ON m.id = c.member_id "
        "WHERE c.hash = ? AND c.kind = ? AND c.expires_at > ? AND m.active = 1",
        _hash(secret), kind, clock.show(ctx.now))


def request_link(ctx, body):
    member = _by_email(ctx, fields.email(body.get("email")))
    # Say nothing either way, so this can't be used to find out who is a member.
    if member and member["active"]:
        mail.login_link(ctx, member, _issue(ctx, "link", member["id"], LINK_LIFETIME))


def log_in(ctx, body):
    member = _holder(ctx, "link", body.get("token"))
    if member is None:
        raise Refused(401, "That login link doesn't work any more. Please ask for a new one.")
    return {"session": _issue(ctx, "session", member["id"], SESSION_LIFETIME),
            "member_id": member["id"], "organiser": bool(member["organiser"])}


def from_session(ctx, session):
    member = _holder(ctx, "session", session)
    if member is None:
        raise Refused(401, "Please log in.")
    return member
