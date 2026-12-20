"""The club's members."""
from . import bookings, checks, history, mail
from .errors import Refused


def view(member):
    return {
        "id": member["id"],
        "email": member["email"] or "",
        "name": member["name"],
        "phone": member["phone"],
        "organiser": bool(member["organiser"]),
        "active": bool(member["active"]),
    }


def listing(ctx):
    return {"members": [view(row) for row in ctx.all("SELECT * FROM members ORDER BY id")]}


def get(ctx, member_id):
    member = ctx.one("SELECT * FROM members WHERE id = ?", member_id)
    if member is None:
        raise Refused(404, "We couldn't find that member.")
    return member


def by_email(ctx, address):
    return ctx.one("SELECT * FROM members WHERE email_key = ?", checks.email_key(address))


def insert(ctx, address, name, phone, organiser=False):
    return ctx.run(
        "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?, ?, ?, ?, ?)",
        address, checks.email_key(address), name, phone, int(organiser)).lastrowid


def ensure_first_organiser(ctx, address):
    """If the club has no organiser (the first start), make this person one."""
    if ctx.one("SELECT 1 FROM members WHERE active = 1 AND organiser = 1"):
        return
    member = by_email(ctx, address)
    if member is None:
        insert(ctx, address, address.split("@")[0], "", organiser=True)
    else:
        ctx.run("UPDATE members SET active = 1, organiser = 1 WHERE id = ?", member["id"])


def add(ctx, actor, body):
    address = checks.email(body.get("email"))
    name = checks.text(body.get("name"), "name")
    phone = checks.text(body.get("phone"), "phone number", required=False, limit=50)
    organiser = checks.flag(body.get("organiser", False), "organiser")
    old = by_email(ctx, address)
    if old is None:
        member_id = insert(ctx, address, name, phone, organiser)
    elif old["active"]:
        raise Refused(409, "There is already a member with that email address.")
    else:  # someone coming back: same record, same history, no old bookings
        member_id = old["id"]
        ctx.run("""UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1
                   WHERE id = ?""", address, name, phone, int(organiser), member_id)
    history.record(ctx, actor["id"], "member_add", member_id=member_id)
    mail.queue(ctx, "welcome", address, {"member_name": name}, member_id=member_id)
    return {"id": member_id}


def _keep_an_organiser(ctx, member):
    if not (member["active"] and member["organiser"]):
        return
    others = ctx.one(
        "SELECT COUNT(*) FROM members WHERE active = 1 AND organiser = 1 AND id != ?",
        member["id"])[0]
    if not others:
        raise Refused(409, "The club must have at least one organiser. "
                           "Make someone else an organiser first.")


def update(ctx, actor, member_id, body):
    member = get(ctx, member_id)
    if not member["active"]:  # erased members are inactive too
        raise Refused(404, "We couldn't find that member.")
    changes = {}
    if "name" in body:
        changes["name"] = checks.text(body["name"], "name")
    if "phone" in body:
        changes["phone"] = checks.text(body["phone"], "phone number", required=False, limit=50)
    if "email" in body:
        address = checks.email(body["email"])
        other = by_email(ctx, address)
        if other is not None and other["id"] != member_id:
            raise Refused(409, "There is already a member with that email address.")
        changes.update(email=address, email_key=checks.email_key(address))
        if changes["email_key"] != member["email_key"]:
            # Links and unsent mail for the old address must not work or arrive.
            ctx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
            ctx.run("UPDATE mail SET to_addr = ? WHERE member_id = ? AND kind != 'login'",
                    address, member_id)
            ctx.run("DELETE FROM mail WHERE member_id = ? AND kind = 'login'", member_id)
    if "organiser" in body:
        organiser = checks.flag(body["organiser"], "organiser")
        if not organiser:
            _keep_an_organiser(ctx, member)
            ctx.run("DELETE FROM trip_contacts WHERE member_id = ?", member_id)
        changes["organiser"] = int(organiser)
    for name, value in changes.items():
        ctx.run(f"UPDATE members SET {name} = ? WHERE id = ?", value, member_id)
    history.record(ctx, actor["id"], "member_update", member_id=member_id)
    return view(get(ctx, member_id))


def _switch_off(ctx, actor, member):
    _keep_an_organiser(ctx, member)
    member_id = member["id"]
    ctx.run("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", member_id)
    for table in ("sessions", "login_tokens", "trip_contacts", "mail"):
        ctx.run(f"DELETE FROM {table} WHERE member_id = ?", member_id)
    bookings.release_all(ctx, actor["id"], member_id)


def remove(ctx, actor, member_id):
    member = get(ctx, member_id)
    if member["active"]:
        _switch_off(ctx, actor, member)
        history.record(ctx, actor["id"], "member_remove", member_id=member_id)


def erase(ctx, actor, member_id):
    """Remove a person's details, leaving unnamed entries in trips and the history."""
    member = get(ctx, member_id)
    if member["erased"]:
        return
    _switch_off(ctx, actor, member)
    ctx.run("DELETE FROM mail WHERE about_id = ? OR to_addr = ?", member_id, member["email"])
    ctx.run("DELETE FROM login_requests WHERE email_key = ?", member["email_key"])
    ctx.run("""UPDATE members SET email = NULL, email_key = NULL, name = 'Former member',
               phone = '', erased = 1 WHERE id = ?""", member_id)
    ctx.run("""UPDATE bookings SET guest_name = 'Former member'
               WHERE member_id = ? AND guest_name IS NOT NULL""", member_id)
    history.record(ctx, actor["id"], "member_erase", member_id=member_id)
