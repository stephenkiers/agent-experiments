"""Members, organisers and logging in."""
import hashlib
import secrets
from datetime import timedelta

from . import mail, signups, timeutil, validate, waiting
from .errors import Refused, StartupError

LOGIN_LINK = "https://club.example/login?token="


def _hash(secret):
    return hashlib.sha256(secret.encode()).hexdigest()


def active_member(ctx, member_id):
    member = None
    if type(member_id) is int and 0 < member_id < 2 ** 62:
        member = ctx.one("SELECT * FROM members WHERE id = ? AND active", member_id)
    if member is None:
        raise Refused("There is no such member.", 404)
    return member


def ensure_first_organiser(ctx, address):
    """On the very first start only, create the organiser named in the environment."""
    if ctx.one("SELECT 1 FROM meta WHERE key = 'first_organiser'"):
        return
    try:
        address = validate.clean_email(address)
    except Refused:
        raise StartupError("ORGANISER_EMAIL must be set to an email address on first start")
    member_id = ctx.run(
        "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?, ?, ?, '', 1)",
        address, validate.email_key(address), address.split("@")[0]).lastrowid
    ctx.run("INSERT INTO meta VALUES ('first_organiser', ?)", str(member_id))


# ---- logging in ------------------------------------------------------------

def request_link(ctx, body):
    """Always succeeds quietly, so nobody can find out who is a member."""
    address = body.get("email")
    if not isinstance(address, str) or len(address) > 254:
        raise Refused("'email' is required.", 400)
    key = validate.email_key(address)
    ctx.run("DELETE FROM login_requests WHERE at <= ?",
            timeutil.stamp(ctx.now - timedelta(hours=1)))
    recent = ctx.one("SELECT COUNT(*) FROM login_requests WHERE email_key = ?", key)[0]
    if recent >= ctx.config.login_links_per_hour:
        return
    ctx.run("INSERT INTO login_requests VALUES (?, ?)", key, timeutil.stamp(ctx.now))
    member = ctx.one("SELECT * FROM members WHERE email_key = ? AND active", key)
    if member is None:
        return
    token = secrets.token_urlsafe(32)
    days = ctx.config.login_link_days
    ctx.run("INSERT INTO login_tokens VALUES (?, ?, ?)",
            _hash(token), member["id"], timeutil.stamp(ctx.now + timedelta(days=days)))
    mail.queue(ctx, "login", member=member, token_hash=_hash(token),
               link=LOGIN_LINK + token, days=days)


def log_in(ctx, body):
    token = body.get("token")
    if not isinstance(token, str):
        raise Refused("'token' is required.", 400)
    row = ctx.one(
        "SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id"
        " WHERE t.hash = ? AND t.expires > ? AND m.active",
        _hash(token), timeutil.stamp(ctx.now))
    if row is None:
        raise Refused("This login link is no longer valid. Please ask for a new one.", 401)
    session = secrets.token_urlsafe(32)
    ctx.run("INSERT INTO sessions VALUES (?, ?, ?)", _hash(session), row["id"],
            timeutil.stamp(ctx.now + timedelta(days=ctx.config.session_days)))
    return {"session": session, "member_id": row["id"], "organiser": bool(row["organiser"])}


def session_member(ctx, session):
    member = ctx.one(
        "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id"
        " WHERE s.hash = ? AND s.expires > ? AND m.active",
        _hash(session), timeutil.stamp(ctx.now))
    if member is None:
        raise Refused("Please log in.", 401)
    return member


def log_out(ctx, session):
    ctx.run("DELETE FROM sessions WHERE hash = ?", _hash(session))


def sign_out_everywhere(ctx, member_id):
    """End every session and cancel every login link, e.g. for a lost phone."""
    ctx.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    ctx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)


# ---- managing members ------------------------------------------------------

def add(ctx, actor, body):
    address = validate.clean_email(body.get("email"))
    name = validate.one_line(body.get("name"), "name", 100)
    phone = validate.one_line(body.get("phone"), "phone", 40)
    organiser = validate.flag(body.get("organiser", False), "organiser")
    key = validate.email_key(address)
    existing = ctx.one("SELECT * FROM members WHERE email_key = ?", key)
    if existing and existing["active"]:
        raise Refused("A member with that email address already exists.")
    if existing:  # a returning member gets their record and history back
        member_id = existing["id"]
        ctx.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1"
                " WHERE id = ?", address, name, phone, organiser, member_id)
    else:
        member_id = ctx.run(
            "INSERT INTO members (email, email_key, name, phone, organiser)"
            " VALUES (?, ?, ?, ?, ?)", address, key, name, phone, organiser).lastrowid
    mail.queue(ctx, "welcome", member=active_member(ctx, member_id))
    ctx.log(actor, "member_restored" if existing else "member_added", member_id=member_id,
            details="as organiser" if organiser else "")
    return member_id


def _keep_an_organiser(ctx, member):
    if member["organiser"] and ctx.one(
            "SELECT COUNT(*) FROM members WHERE active AND organiser")[0] <= 1:
        raise Refused("The club must have at least one organiser.")


def edit(ctx, actor, member_id, body):
    member = active_member(ctx, member_id)
    new = {}
    if "name" in body:
        new["name"] = validate.one_line(body["name"], "name", 100)
    if "phone" in body:
        new["phone"] = validate.one_line(body["phone"], "phone", 40)
    if "organiser" in body:
        new["organiser"] = int(validate.flag(body["organiser"], "organiser"))
    if "email" in body:
        new["email"] = validate.clean_email(body["email"])
        key = validate.email_key(new["email"])
        if ctx.one("SELECT 1 FROM members WHERE email_key = ? AND id != ?", key, member_id):
            raise Refused("Another member record already has that email address.")
        if key != member["email_key"]:
            new["email_key"] = key
            sign_out_everywhere(ctx, member_id)
    changed = {key: value for key, value in new.items() if value != member[key]}
    if changed.get("organiser") == 0:
        _keep_an_organiser(ctx, member)
        ctx.run("DELETE FROM trip_contacts WHERE member_id = ?", member_id)
    for column, value in changed.items():
        ctx.run(f"UPDATE members SET {column} = ? WHERE id = ?", value, member_id)
    if changed:
        ctx.log(actor, "member_changed", member_id=member_id, details="; ".join(
            f"{key}: {member[key]!r} -> {value!r}"
            for key, value in changed.items() if key != "email_key"))


def remove(ctx, actor, member_id):
    """Switch a member off. Past trips keep them; future places are passed on."""
    member = active_member(ctx, member_id)
    _keep_an_organiser(ctx, member)
    ctx.run("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", member_id)
    ctx.run("DELETE FROM trip_contacts WHERE member_id = ?", member_id)
    sign_out_everywhere(ctx, member_id)
    ctx.log(actor, "member_removed", member_id=member_id)
    for trip in waiting.upcoming_trips(ctx):
        booking = ctx.one("SELECT * FROM bookings WHERE trip_id = ? AND member_id = ?",
                          trip["id"], member_id)
        if booking:
            count = waiting.size(booking)
            signups.release(ctx, trip, member, booking,
                            f"{member['name']} has been removed from the club"
                            f" ({count} place{'s' if count > 1 else ''} given up).")
            ctx.log(actor, "dropout", trip["id"], member_id,
                    f"removed from the club, was {booking['status']}")


def listing(ctx):
    return [{"id": m["id"], "name": m["name"], "email": m["email"], "phone": m["phone"],
             "organiser": bool(m["organiser"]), "active": bool(m["active"])}
            for m in ctx.all("SELECT * FROM members ORDER BY name, id")]
