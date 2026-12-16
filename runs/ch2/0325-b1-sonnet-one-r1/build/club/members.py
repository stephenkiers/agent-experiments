"""The club's members. They are switched off, never deleted, so that trip history stays."""
from . import bookings, validate
from .clock import stamp
from .db import every, one
from .errors import conflict, not_found

FORMER = "Former member"


def short_name(name):
    """'Mary O.' for Mary O'Brien, which is all other members see."""
    parts = name.split()
    if name == FORMER or len(parts) < 2:
        return name
    return f"{parts[0]} {parts[-1][0].upper()}."


def public(member):
    return {"id": member["id"], "name": member["name"], "email": member["email"],
            "phone": member["phone"], "organiser": bool(member["organiser"])}


def get_member(ctx, member_id):
    member = one(ctx.db, "SELECT * FROM members WHERE id = ?", member_id)
    if not member:
        raise not_found("member")
    return member


def everyone(ctx):
    return [{**public(m), "active": bool(m["active"])}
            for m in every(ctx.db, "SELECT * FROM members ORDER BY id")]


def _check_free(ctx, address, member_id=None):
    other = one(ctx.db, "SELECT id FROM members WHERE email_key = ?", validate.email_key(address))
    if other and other["id"] != member_id:
        raise conflict("email_taken", "Another member already has that email address.")


def add(ctx, actor, body):
    """Add someone, or bring back a switched-off member with the same address."""
    validate.only(body, "email", "name", "phone", "organiser")
    address = validate.email(body.get("email"))
    name = validate.text(body.get("name"), "name")
    phone = validate.text(body.get("phone"), "phone", required=False, limit=50)
    organiser = validate.boolean(body.get("organiser", False), "organiser")
    old = one(ctx.db, "SELECT * FROM members WHERE email_key = ? AND NOT active",
              validate.email_key(address))
    if old:
        member_id = old["id"]
        ctx.db.execute("UPDATE members SET name = ?, email = ?, phone = ?, organiser = ?, active = 1 "
                       "WHERE id = ?", (name, address, phone, organiser, member_id))
    else:
        _check_free(ctx, address)
        member_id = ctx.db.execute(
            "INSERT INTO members (name, email, email_key, phone, organiser) VALUES (?, ?, ?, ?, ?)",
            (name, address, validate.email_key(address), phone, organiser)).lastrowid
    ctx.record(actor, "member_added", member_id)
    return member_id


def change(ctx, actor, member_id, body):
    member = get_member(ctx, member_id)
    validate.only(body, "name", "phone", "email", "organiser")
    new = dict(member)
    if "name" in body:
        new["name"] = validate.text(body["name"], "name")
    if "phone" in body:
        new["phone"] = validate.text(body["phone"], "phone", required=False, limit=50)
    if "organiser" in body:
        new["organiser"] = int(validate.boolean(body["organiser"], "organiser"))
    if "email" in body:
        new["email"] = validate.email(body["email"])
        _check_free(ctx, new["email"], member_id)
    if new == dict(member):
        return
    if member["email"] is None:
        raise conflict("not_allowed", "An erased record cannot be changed.")
    if new["organiser"] and not member["active"]:
        raise conflict("not_allowed", "A switched-off member cannot be an organiser.")
    if member["organiser"] and not new["organiser"]:
        _keep_an_organiser(ctx, member)
        ctx.db.execute("DELETE FROM contacts WHERE member_id = ?", (member_id,))
    ctx.db.execute("UPDATE members SET name = ?, phone = ?, organiser = ?, email = ?, email_key = ? "
                   "WHERE id = ?", (new["name"], new["phone"], new["organiser"], new["email"],
                                    validate.email_key(new["email"]), member_id))
    if new["email"] != member["email"]:
        # Links sent to the old address stop working; other unsent mail follows the member.
        ctx.db.execute("DELETE FROM tokens WHERE member_id = ?", (member_id,))
        ctx.db.execute("DELETE FROM mail WHERE kind = 'login' AND to_addr = ?", (member["email"],))
        ctx.db.execute("UPDATE mail SET to_addr = ?, next_try = NULL WHERE to_addr = ?",
                       (new["email"], member["email"]))
    ctx.record(actor, "member_changed", member_id)


def _keep_an_organiser(ctx, member):
    if member["organiser"] and not one(
            ctx.db, "SELECT 1 FROM members WHERE organiser AND active AND id != ?", member["id"]):
        raise conflict("last_organiser", "The club must always have an organiser. Make someone else one first.")


def switch_off(ctx, actor, member_id):
    """Log them out and pass their future places on. They are not emailed."""
    member = get_member(ctx, member_id)
    if not member["active"]:
        return
    _keep_an_organiser(ctx, member)
    ctx.db.execute("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", (member_id,))
    for table in ("sessions", "tokens", "contacts"):
        ctx.db.execute(f"DELETE FROM {table} WHERE member_id = ?", (member_id,))
    ctx.db.execute("DELETE FROM mail WHERE kind = 'login' AND to_addr = ?", (member["email"],))
    ctx.record(actor, "member_switched_off", member_id)
    for trip in every(ctx.db, "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id "
                              "WHERE b.member_id = ? AND NOT t.cancelled AND t.starts_at > ?",
                      member_id, stamp(ctx.now)):
        bookings.drop_out(ctx, actor, trip, member_id, tell_member=False)


def erase(ctx, actor, member_id):
    """Switch off and wipe personal details, leaving an anonymous entry in the history."""
    member = get_member(ctx, member_id)
    if member["email"] is None:
        return
    switch_off(ctx, actor, member_id)
    ctx.db.execute("DELETE FROM mail WHERE member_id = ? OR to_addr = ?", (member_id, member["email"]))
    ctx.db.execute("DELETE FROM link_requests WHERE email_key = ?", (member["email_key"],))
    ctx.db.execute("UPDATE bookings SET guest_name = 'Guest' WHERE member_id = ? AND guest_name IS NOT NULL",
                   (member_id,))
    ctx.db.execute("UPDATE members SET name = ?, email = NULL, email_key = NULL, phone = '' WHERE id = ?",
                   (FORMER, member_id))
    ctx.record(actor, "member_erased", member_id)
