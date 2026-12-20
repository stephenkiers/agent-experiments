"""The membership list."""
from . import accounts, bookings, fields
from .errors import Refused

FORMER = "Former member"


def public(member):
    return {"id": member["id"], "name": member["name"], "email": member["email"] or "",
            "phone": member["phone"], "organiser": bool(member["organiser"]),
            "active": bool(member["active"]), "hidden": bool(member["hidden"])}


def me(ctx):
    m = ctx.user
    return {"member_id": m["id"], "name": m["name"], "email": m["email"], "phone": m["phone"],
            "organiser": bool(m["organiser"])}


def listing(ctx):
    return {"members": [public(m) for m in ctx.all("SELECT * FROM members ORDER BY id")]}


def find(ctx, member_id):
    member = ctx.one("SELECT * FROM members WHERE id=?", member_id)
    if member is None:
        raise Refused("not_found", "There is no such member.")
    return member


def create_first_organiser(ctx, address):
    email, key = fields.clean_email(address)
    ctx.run("INSERT INTO members (email, email_key, name, organiser) VALUES (?,?,?,1)",
            email, key, "Organiser")


def add(ctx, body):
    """Add someone, or switch their old record back on if the address was here before."""
    email, key = fields.clean_email(body.get("email"))
    name = fields.text(body, "name", required=True)
    phone = fields.text(body, "phone") if body.get("phone") is not None else ""
    organiser = fields.flag(body, "organiser")
    old = ctx.one("SELECT * FROM members WHERE email_key=?", key)
    if old and old["active"]:
        raise Refused("duplicate_email", "There is already a member with that email address.")
    if old:
        member_id = old["id"]
        ctx.run("UPDATE members SET email=?, name=?, phone=?, organiser=?, active=1 WHERE id=?",
                email, name, phone, organiser, member_id)
    else:
        member_id = ctx.run("INSERT INTO members (email, email_key, name, phone, organiser) "
                            "VALUES (?,?,?,?,?)", email, key, name, phone, organiser).lastrowid
    ctx.record("member_added", member_id)
    ctx.tell("welcome", find(ctx, member_id))
    return {"id": member_id}


def _keep_an_organiser(ctx, member):
    if member["organiser"] and member["active"]:
        others = ctx.one("SELECT COUNT(*) FROM members WHERE organiser=1 AND active=1 AND id<>?",
                         member["id"])[0]
        if not others:
            raise Refused("last_organiser", "The club must have at least one organiser. "
                          "Make someone else an organiser first.")


def change(ctx, member_id, body):
    own = member_id == ctx.user["id"]
    if not ctx.user["organiser"] and not (own and set(body) <= {"name", "phone"}):
        raise Refused("not_allowed", "You can change only your own name and phone number.")
    member = find(ctx, member_id)
    if not member["active"]:     # erased members are inactive too
        raise Refused("not_found", "There is no such member.")
    new = {}
    if "name" in body:
        new["name"] = fields.text(body, "name", required=True)
    if "phone" in body:
        new["phone"] = "" if body["phone"] is None else fields.text(body, "phone")
    if "hidden" in body:
        new["hidden"] = fields.flag(body, "hidden")
    if "email" in body:
        new["email"], new["email_key"] = fields.clean_email(body["email"])
        if ctx.one("SELECT 1 FROM members WHERE email_key=? AND id<>?", new["email_key"], member_id):
            raise Refused("duplicate_email", "There is already a record with that email address.")
    if "organiser" in body:
        new["organiser"] = fields.flag(body, "organiser")
        if not new["organiser"]:
            _keep_an_organiser(ctx, member)
            ctx.run("DELETE FROM contacts WHERE member_id=?", member_id)
    if new:
        columns = ", ".join(f"{name}=?" for name in new)     # names are fixed above
        ctx.run(f"UPDATE members SET {columns} WHERE id=?", *new.values(), member_id)
        if "email_key" in new and new["email_key"] != member["email_key"]:
            ctx.run("DELETE FROM login_tokens WHERE member_id=?", member_id)  # sent to the old one
            ctx.run("DELETE FROM mail WHERE member_id=? AND kind='login'", member_id)  # unsent
        ctx.record("member_changed", member_id)
    return public(find(ctx, member_id))


def remove(ctx, member_id):
    """Switch a member off. Their history stays; their future places are passed on."""
    member = find(ctx, member_id)
    if not member["active"]:
        return {}
    _keep_an_organiser(ctx, member)
    ctx.run("UPDATE members SET active=0, organiser=0 WHERE id=?", member_id)
    accounts.forget_logins(ctx, member_id)
    ctx.run("DELETE FROM contacts WHERE member_id=?", member_id)
    ctx.run("DELETE FROM mail WHERE member_id=?", member_id)
    ctx.record("member_removed", member_id)
    bookings.release_all(ctx, member_id)
    return {}


def erase(ctx, member_id):
    """Remove, then wipe name, email and phone. History shows "Former member"."""
    member = find(ctx, member_id)
    if member["erased"]:
        return {}
    remove(ctx, member_id)
    ctx.run("DELETE FROM mail WHERE about_id=?", member_id)
    ctx.run("DELETE FROM link_requests WHERE email_key=?", member["email_key"])
    ctx.run("UPDATE members SET email=NULL, email_key=NULL, name=?, phone='', hidden=0, erased=1 "
            "WHERE id=?", FORMER, member_id)
    ctx.run("UPDATE bookings SET guest_name='Former guest' WHERE member_id=? "
            "AND guest_name IS NOT NULL", member_id)
    ctx.record("member_erased", member_id)
    return {}
