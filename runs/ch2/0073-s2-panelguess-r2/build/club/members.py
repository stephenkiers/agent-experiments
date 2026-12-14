"""The membership list, looked after by organisers."""
from . import accounts, bookings, fields, history, mail, notify
from .errors import Refused


def public(row):
    """A member as organisers see them."""
    return {
        "id": row["id"], "name": row["name"], "email": row["email"], "phone": row["phone"],
        "organiser": bool(row["organiser"]), "active": bool(row["active"]),
        "hidden": bool(row["hidden"]), "erased": bool(row["erased"]),
    }


def get(ctx, member_id):
    row = ctx.one("SELECT * FROM members WHERE id = ?", member_id)
    if row is None:
        raise Refused("There is no such member.", 404)
    return row


def everyone(ctx):
    return [public(row) for row in ctx.all("SELECT * FROM members ORDER BY name, id")]


def ensure_first_organiser(ctx, address):
    if ctx.one("SELECT 1 FROM meta WHERE key = 'first_organiser'"):
        return
    address = fields.email(address)
    cursor = ctx.run(
        "INSERT INTO members (email, email_key, name, organiser) VALUES (?, ?, 'Organiser', 1)",
        address, fields.email_key(address),
    )
    ctx.run("INSERT INTO meta VALUES ('first_organiser', ?)", str(cursor.lastrowid))


def add(ctx, actor, body):
    """Adds a member, or brings back a removed one with the same address."""
    address = fields.email(body.get("email"))
    name = fields.text(body.get("name"), "A name")
    phone = fields.text(body.get("phone"), "The phone number", required=False, limit=40)
    organiser = fields.flag(body.get("organiser", False), "organiser")
    old = ctx.one("SELECT * FROM members WHERE email_key = ?", fields.email_key(address))
    if old is not None and old["active"]:
        raise Refused("There is already a member with that email address.")
    if old is None:
        member_id = ctx.run(
            "INSERT INTO members (email, email_key, name, phone, organiser)"
            " VALUES (?, ?, ?, ?, ?)",
            address, fields.email_key(address), name, phone, organiser,
        ).lastrowid
    else:
        member_id = old["id"]
        ctx.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1"
                " WHERE id = ?", address, name, phone, organiser, member_id)
    history.record(ctx, actor["id"], "member_restored" if old else "member_added",
                   member_id=member_id, organiser=organiser)
    notify.send(ctx, "welcome", get(ctx, member_id))
    return member_id


def _keep_an_organiser(ctx, member):
    if member["organiser"] and member["active"]:
        others = ctx.one("SELECT COUNT(*) FROM members WHERE organiser AND active AND id != ?",
                         member["id"])[0]
        if not others:
            raise Refused("The club must have at least one organiser. Make someone else an "
                          "organiser first.")


def change(ctx, actor, member_id, body):
    member = get(ctx, member_id)
    if not member["active"]:
        raise Refused("That member has been removed. Add them again to bring them back.")
    updates = {}
    if "name" in body:
        updates["name"] = fields.text(body["name"], "A name")
    if "phone" in body:
        updates["phone"] = fields.text(body["phone"], "The phone number", required=False, limit=40)
    if "email" in body:
        address = fields.email(body["email"])
        key = fields.email_key(address)
        if ctx.one("SELECT 1 FROM members WHERE email_key = ? AND id != ?", key, member_id):
            raise Refused("Another member record already has that email address.")
        updates["email"], updates["email_key"] = address, key
    for name in ("organiser", "hidden"):
        if name in body:
            updates[name] = int(fields.flag(body[name], name))
    updates = {key: value for key, value in updates.items() if value != member[key]}
    if not updates:
        return
    if updates.get("organiser") == 0:
        _keep_an_organiser(ctx, member)
        ctx.run("DELETE FROM trip_contacts WHERE member_id = ?", member_id)
    if "email_key" in updates:
        accounts.cancel_links(ctx, member_id)
        mail.readdress(ctx, member_id, updates["email"])
    columns = ", ".join(f"{column} = ?" for column in updates)  # names are our own, not input
    ctx.run(f"UPDATE members SET {columns} WHERE id = ?", *updates.values(), member_id)
    history.record(
        ctx, actor["id"], "member_changed", member_id=member_id,
        changed=[column for column in updates if column != "email_key"],
        **{key: bool(updates[key]) for key in ("organiser", "hidden") if key in updates},
    )


def remove(ctx, actor, member_id):
    """Switches a member off. Past trips keep them; future places are passed on."""
    member = get(ctx, member_id)
    if not member["active"]:
        return
    _keep_an_organiser(ctx, member)
    ctx.run("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", member_id)
    ctx.run("DELETE FROM trip_contacts WHERE member_id = ?", member_id)
    accounts.sign_out_everywhere(ctx, member_id)
    history.record(ctx, actor["id"], "member_removed", member_id=member_id)
    bookings.release_all(ctx, actor, get(ctx, member_id))


def erase(ctx, actor, member_id):
    """Wipes a removed member's personal details, leaving an anonymous place in history."""
    member = get(ctx, member_id)
    if member["active"]:
        raise Refused("Remove this member from the club before erasing their details.")
    if member["erased"]:
        return
    ctx.run("DELETE FROM login_requests WHERE email_key = ?", member["email_key"])
    ctx.run("UPDATE members SET email = NULL, email_key = NULL, name = 'Former member',"
            " phone = '', hidden = 0, erased = 1 WHERE id = ?", member_id)
    ctx.run("UPDATE bookings SET guest_name = 'Guest' WHERE member_id = ?"
            " AND guest_name IS NOT NULL", member_id)
    ctx.run("UPDATE log SET guest_name = NULL WHERE member_id = ?", member_id)
    ctx.run("DELETE FROM mail WHERE member_id = ? OR about_id = ?", member_id, member_id)
    history.record(ctx, actor["id"], "member_erased", member_id=member_id)


def sign_out(ctx, actor, member_id):
    get(ctx, member_id)
    accounts.sign_out_everywhere(ctx, member_id)
    history.record(ctx, actor["id"], "member_signed_out", member_id=member_id)


