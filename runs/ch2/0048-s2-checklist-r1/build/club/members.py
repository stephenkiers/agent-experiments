"""Members, and logging in by emailed link."""
import hashlib
import secrets

from . import bookings, fields, mail
from .errors import Refused

DAY = 86_400
LINK_LIFETIME = 7 * DAY
SESSION_LIFETIME = 90 * DAY


def _hash(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def get(ctx, member_id):
    """An active member."""
    member = None
    if type(member_id) is int and 0 < member_id < 2**62:
        member = ctx.db.execute("SELECT * FROM members WHERE id = ? AND active",
                                (member_id,)).fetchone()
    if not member:
        raise Refused(404, "No such member.")
    return member


def _by_email(ctx, address):
    return ctx.db.execute("SELECT * FROM members WHERE email = ?", (address,)).fetchone()


def ensure_first_organiser(ctx, address):
    """Create the configured organiser; restore them if no organiser is left at all."""
    any_organiser = ctx.db.execute(
        "SELECT 1 FROM members WHERE active AND organiser").fetchone()
    if not address:
        if not any_organiser:
            raise SystemExit("Set ORGANISER_EMAIL to the first organiser's address.")
        return
    address = fields.email(address)
    member = _by_email(ctx, address)
    if not member:
        ctx.db.execute("INSERT INTO members (email, name, phone, organiser) "
                       "VALUES (?, 'Organiser', '', 1)", (address,))
    elif not any_organiser:
        ctx.db.execute("UPDATE members SET organiser = 1, active = 1 WHERE id = ?",
                       (member["id"],))


def request_login(ctx, address):
    """Silent for unknown addresses, so nobody can find out who is in the club."""
    ctx.db.execute("DELETE FROM login_tokens WHERE expires <= ?", (ctx.now,))
    member = _by_email(ctx, fields.normal_email(address))
    if member and member["active"]:
        token = secrets.token_urlsafe(32)
        expires = ctx.now + LINK_LIFETIME
        ctx.db.execute("INSERT INTO login_tokens VALUES (?, ?, ?)",
                       (_hash(token), member["id"], expires))
        mail.login_link(ctx, member, token, expires)


def _holder(ctx, table, secret):
    return ctx.db.execute(
        f"SELECT m.* FROM {table} t JOIN members m ON m.id = t.member_id "
        "WHERE t.hash = ? AND t.expires > ? AND m.active", (_hash(secret), ctx.now)).fetchone()


def log_in(ctx, token) -> dict:
    """A link may be used more than once until it expires."""
    member = isinstance(token, str) and _holder(ctx, "login_tokens", token)
    if not member:
        raise Refused(401, "This login link is not valid or has expired. Ask for a new one.")
    session = secrets.token_urlsafe(32)
    ctx.db.execute("DELETE FROM sessions WHERE expires <= ?", (ctx.now,))
    ctx.db.execute("INSERT INTO sessions VALUES (?, ?, ?)",
                   (_hash(session), member["id"], ctx.now + SESSION_LIFETIME))
    return {"session": session, "member_id": member["id"],
            "organiser": bool(member["organiser"])}


def for_session(ctx, session):
    member = session and _holder(ctx, "sessions", session)
    if not member:
        raise Refused(401, "Please log in.")
    return member


def public(member) -> dict:
    """A member's own record, also what organisers see."""
    return {"id": member["id"], "email": member["email"], "name": member["name"],
            "phone": member["phone"], "organiser": bool(member["organiser"])}


def everyone(ctx) -> list:
    rows = ctx.db.execute("SELECT * FROM members WHERE active ORDER BY name, id").fetchall()
    return [public(row) for row in rows]


def add(ctx, body) -> int:
    """Adding the address of a former member switches them back on, history and all."""
    address = fields.email(body.get("email"))
    name = fields.text(body.get("name"), "name", limit=100)
    phone = fields.text(body.get("phone", ""), "phone", limit=40, required=False)
    organiser = fields.boolean(body.get("organiser", False), "organiser")
    member = _by_email(ctx, address)
    if not member:
        return ctx.db.execute(
            "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
            (address, name, phone, organiser)).lastrowid
    if member["active"]:
        raise Refused(409, "A member with that email address already exists.")
    ctx.db.execute("UPDATE members SET name = ?, phone = ?, organiser = ?, active = 1 "
                   "WHERE id = ?", (name, phone, organiser, member["id"]))
    return member["id"]


def change(ctx, actor, member_id, body):
    """Members may correct their own name and phone; organisers may change anything."""
    if not actor["organiser"] and actor["id"] != member_id:
        raise Refused(403, "You can only change your own details.")
    member = get(ctx, member_id)
    allowed = {"name", "phone"} | ({"email", "organiser"} if actor["organiser"] else set())
    if set(body) - allowed:
        raise Refused(403 if not actor["organiser"] else 400,
                      f"Cannot change: {', '.join(sorted(set(body) - allowed))}")
    values = {}
    if "name" in body:
        values["name"] = fields.text(body["name"], "name", limit=100)
    if "phone" in body:
        values["phone"] = fields.text(body["phone"], "phone", limit=40, required=False)
    if "email" in body:
        values["email"] = fields.email(body["email"])
        other = _by_email(ctx, values["email"])
        if other and other["id"] != member_id:
            raise Refused(409, "Another member already has that email address.")
    if "organiser" in body:
        values["organiser"] = fields.boolean(body["organiser"], "organiser")
        if member["organiser"] and not values["organiser"]:
            _retire_organiser(ctx, actor, member)
    if values:
        ctx.db.execute(f"UPDATE members SET {', '.join(f'{n} = ?' for n in values)} "
                       "WHERE id = ?", [*values.values(), member_id])
    if values.get("email", member["email"]) != member["email"]:
        # Links sent to the old address must stop working.
        ctx.db.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))


def _retire_organiser(ctx, actor, member):
    """Keep at least one organiser, and leave no trip without a contact."""
    if not ctx.db.execute("SELECT 1 FROM members WHERE active AND organiser AND id != ?",
                          (member["id"],)).fetchone():
        raise Refused(409, "The club needs at least one organiser.")
    successor = actor["id"]
    if successor == member["id"]:
        successor = ctx.db.execute(
            "SELECT id FROM members WHERE active AND organiser AND id != ? ORDER BY id",
            (member["id"],)).fetchone()["id"]
    ctx.db.execute(
        "INSERT OR IGNORE INTO trip_contacts SELECT trip_id, ? FROM trip_contacts c "
        "WHERE member_id = ? AND (SELECT COUNT(*) FROM trip_contacts "
        "WHERE trip_id = c.trip_id) = 1", (successor, member["id"]))
    ctx.db.execute("DELETE FROM trip_contacts WHERE member_id = ?", (member["id"],))


def switch_off(ctx, actor, member_id):
    """Members are never deleted: past trips keep showing them."""
    member = get(ctx, member_id)
    if member["organiser"]:
        _retire_organiser(ctx, actor, member)
    upcoming = ctx.db.execute(
        "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id "
        "WHERE b.member_id = ? AND t.starts_at > ? AND NOT t.cancelled ORDER BY t.starts_at",
        (member_id, ctx.now)).fetchall()
    ctx.db.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
    for table in ("sessions", "login_tokens"):
        ctx.db.execute(f"DELETE FROM {table} WHERE member_id = ?", (member_id,))
    for trip in upcoming:
        ctx.db.execute("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?",
                       (trip["id"], member_id))
        bookings.settle(ctx, trip)
        bookings.send_reminders(ctx, trip)
    if upcoming:
        mail.membership_ended(ctx, member, upcoming)
