"""The membership: adding, changing, switching off and erasing people."""
from . import bookings
from .errors import Refused
from .text import clean_email, email_key, line


def get(ctx, member_id):
    member = ctx.one("SELECT * FROM members WHERE id = ?", member_id)
    if member is None:
        raise Refused("not_found", "There is no such member.")
    return member


def get_current(ctx, member_id):
    member = get(ctx, member_id)
    if not member["active"]:
        raise Refused("not_found", "That person is no longer a member.")
    return member


def _email(value):
    email = clean_email(value)
    if email is None:
        raise Refused("bad_request", "A valid email address is needed.")
    return email


def _flag(value, field):
    if not isinstance(value, bool):
        raise Refused("bad_request", f"{field} must be true or false.")
    return int(value)


def ensure_first_organiser(ctx, email):
    """On the very first start, create the organiser named in ORGANISER_EMAIL."""
    if ctx.one("SELECT 1 FROM members"):
        return
    email = clean_email(email)
    if email is None:
        raise ValueError("ORGANISER_EMAIL must be set to an email address for the first start")
    ctx.run("INSERT INTO members (name, email, email_key, organiser) VALUES (?,?,?,1)",
            "Organiser", email, email_key(email))


def add(ctx, mailer, actor, body):
    email = _email(body.get("email"))
    name = line(body.get("name"), "name", limit=100)
    phone = line(body.get("phone"), "phone", required=False, limit=50)
    organiser = _flag(body.get("organiser", False), "organiser")
    existing = ctx.one("SELECT * FROM members WHERE email_key = ?", email_key(email))
    if existing and existing["active"]:
        raise Refused("duplicate_email", "A member with that email address already exists.")
    if existing:  # switch the old record back on, keeping its history
        member_id = existing["id"]
        ctx.run("UPDATE members SET name = ?, email = ?, phone = ?, organiser = ?, active = 1"
                " WHERE id = ?", name, email, phone, organiser, member_id)
    else:
        member_id = ctx.run(
            "INSERT INTO members (name, email, email_key, phone, organiser) VALUES (?,?,?,?,?)",
            name, email, email_key(email), phone, organiser).lastrowid
    ctx.record(actor["id"], "member_added", member_id)
    mailer.queue(ctx, "welcome", email, {"name": name}, member_id=member_id)
    return {"id": member_id}


def _check_not_last_organiser(ctx, member):
    if member["organiser"] and member["active"]:
        others = ctx.one("SELECT COUNT(*) AS n FROM members WHERE organiser = 1 AND active = 1"
                         " AND id != ?", member["id"])["n"]
        if not others:
            raise Refused("last_organiser", "The club must always have at least one organiser.")


def change(ctx, actor, member_id, body):
    """Organisers may change anyone; members only their own name and phone."""
    fields = {"name", "phone", "email", "organiser", "hidden"} & set(body)
    if not actor["organiser"] and (member_id != actor["id"] or fields - {"name", "phone"}):
        raise Refused("not_allowed", "You can only change your own name and phone number.")
    member = get(ctx, member_id)
    if member["erased"]:
        raise Refused("not_found", "That member's details have been erased.")

    new = {}
    if "name" in fields:
        new["name"] = line(body["name"], "name", limit=100)
    if "phone" in fields:
        new["phone"] = line(body["phone"], "phone", required=False, limit=50)
    if "hidden" in fields:
        new["hidden"] = _flag(body["hidden"], "hidden")
    if "organiser" in fields:
        new["organiser"] = _flag(body["organiser"], "organiser")
        if new["organiser"] and not member["active"]:
            raise Refused("bad_request", "Add that person again before making them an organiser.")
        if not new["organiser"]:
            _check_not_last_organiser(ctx, member)
    if "email" in fields:
        new["email"] = _email(body["email"])
        new["email_key"] = email_key(new["email"])
        if ctx.one("SELECT 1 FROM members WHERE email_key = ? AND id != ?",
                   new["email_key"], member_id):
            raise Refused("duplicate_email", "Another member already has that email address.")

    changed = {key: value for key, value in new.items() if value != member[key]}
    if not changed:
        return {}
    for key, value in changed.items():  # keys are the fixed names above
        ctx.run(f"UPDATE members SET {key} = ? WHERE id = ?", value, member_id)
    if "email_key" in changed:  # links sent to the old address stop working
        ctx.run("DELETE FROM login_links WHERE member_id = ?", member_id)
    if changed.get("organiser") == 0:
        ctx.run("DELETE FROM trip_contacts WHERE member_id = ?", member_id)
    ctx.record(actor["id"], "member_changed", member_id)
    return {}


def remove(ctx, mailer, actor, member_id):
    """Switch a member off. Past trips still show them; future places are passed on."""
    member = get(ctx, member_id)
    if not member["active"]:
        return {}
    _check_not_last_organiser(ctx, member)
    ctx.run("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", member_id)
    for table in ("sessions", "login_links", "trip_contacts"):
        ctx.run(f"DELETE FROM {table} WHERE member_id = ?", member_id)
    ctx.run("DELETE FROM mail WHERE member_id = ?", member_id)
    ctx.record(actor["id"], "member_removed", member_id)
    future = ctx.all("SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id"
                     " WHERE b.member_id = ? AND t.starts_at > ? AND t.cancelled = 0",
                     member_id, ctx.now)
    for trip in future:
        ctx.run("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?", trip["id"], member_id)
        ctx.record(actor["id"], "dropped_out", member_id, trip["id"])
        bookings.late_news(ctx, mailer, trip,
                           f"{member['name']} is no longer a member and has been taken off.",
                           member["name"])
        bookings.settle(ctx, mailer, trip["id"])
    return {}


def erase(ctx, mailer, actor, member_id):
    """Remove a member and wipe their personal details, keeping an anonymous history."""
    member = get(ctx, member_id)
    if member["erased"]:
        return {}
    remove(ctx, mailer, actor, member_id)
    ctx.run("DELETE FROM mail WHERE recipient = ?", member["email"])
    ctx.run("DELETE FROM login_requests WHERE email_key = ?", member["email_key"])
    ctx.run("UPDATE members SET name = 'Former member', email = NULL, email_key = NULL,"
            " phone = '', erased = 1 WHERE id = ?", member_id)
    ctx.run("UPDATE bookings SET guest_name = 'Guest' WHERE member_id = ?"
            " AND guest_name IS NOT NULL", member_id)
    ctx.record(actor["id"], "member_erased", member_id)
    return {}


def public(member):
    return {"name": member["name"], "email": member["email"], "phone": member["phone"],
            "organiser": bool(member["organiser"])}


def me(member):
    return {"member_id": member["id"], **public(member)}


def listing(ctx):
    return {"members": [
        {"id": m["id"], **public(m), "active": bool(m["active"]), "hidden": bool(m["hidden"])}
        for m in ctx.all("SELECT * FROM members ORDER BY id")]}
