"""Adding, correcting, removing and erasing members."""
from . import auth, bookings, fields
from .errors import Refused

ERASED = "(erased member)"


def _get(ctx, member_id):
    member = ctx.one("SELECT * FROM members WHERE id = ?", member_id)
    if member is None:
        raise Refused(404, "There is no such member.")
    return member


def _require_another_organiser(ctx, member):
    if member["organiser"] and not ctx.one(
            "SELECT 1 FROM members WHERE active AND organiser AND id != ?", member["id"]):
        raise Refused(409, "The club must have at least one organiser.")


def ensure_first_organiser(ctx, address):
    if ctx.one("SELECT 1 FROM members"):
        return
    address = fields.email({"ORGANISER_EMAIL": address}, "ORGANISER_EMAIL")
    member_id = ctx.run(
        "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?, ?, ?, '', 1)",
        address, fields.email_key(address), "Organiser").lastrowid
    ctx.run("INSERT INTO meta VALUES ('first_organiser', ?)", str(member_id))


def add(ctx, actor, body):
    """Adding a removed member's address switches their old record back on."""
    address = fields.email(body)
    name = fields.text(body, "name", required=True)
    phone = fields.text(body, "phone", "", max_length=50)
    organiser = fields.flag(body, "organiser")
    key = fields.email_key(address)
    old = ctx.one("SELECT * FROM members WHERE email_key = ?", key)
    if old is None:
        member_id = ctx.run(
            "INSERT INTO members (email, email_key, name, phone, organiser) "
            "VALUES (?, ?, ?, ?, ?)", address, key, name, phone, organiser).lastrowid
    elif old["active"]:
        raise Refused(409, "There is already a member with that email address.")
    else:
        member_id = old["id"]
        ctx.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1 "
                "WHERE id = ?", address, name, phone, organiser, member_id)
    ctx.record(actor, "member_added" if old is None else "member_restored",
               member_id=member_id, organiser=organiser)
    return member_id


def update(ctx, actor, member_id, body):
    member = _get(ctx, member_id)
    if not member["active"]:
        raise Refused(409, "That member has been removed.")
    new = {}
    if "email" in body:
        new["email"] = fields.email(body)
        new["email_key"] = fields.email_key(new["email"])
        if ctx.one("SELECT 1 FROM members WHERE email_key = ? AND id != ?",
                   new["email_key"], member_id):
            raise Refused(409, "There is already a member, or removed member, with that address.")
    if "name" in body:
        new["name"] = fields.text(body, "name", required=True)
    if "phone" in body:
        new["phone"] = fields.text(body, "phone", max_length=50)
    if "organiser" in body:
        new["organiser"] = int(fields.flag(body, "organiser"))
    changed = {k: v for k, v in new.items() if v != member[k]}
    if changed.get("organiser") == 0:
        _require_another_organiser(ctx, member)
        ctx.run("DELETE FROM trip_contacts WHERE member_id = ?", member_id)
    for column, value in changed.items():        # column names come from the list above
        ctx.run(f"UPDATE members SET {column} = ? WHERE id = ?", value, member_id)
    if "email_key" in changed:
        # The old address may belong to someone else.
        auth.revoke_all(ctx, member_id)
        ctx.run("DELETE FROM mail WHERE member_id = ?", member_id)
    if changed:
        ctx.record(actor, "member_changed", member_id=member_id,
                   fields=sorted(set(changed) - {"email_key"}))


def remove(ctx, actor, member_id):
    member = _get(ctx, member_id)
    if not member["active"]:
        raise Refused(409, "That member has already been removed.")
    _require_another_organiser(ctx, member)
    ctx.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    auth.revoke_all(ctx, member_id)
    ctx.run("DELETE FROM trip_contacts WHERE member_id = ?", member_id)
    ctx.run("DELETE FROM mail WHERE member_id = ?", member_id)
    ctx.record(actor, "member_removed", member_id=member_id)
    # Past trips keep them; future places go to whoever is waiting.
    for booking in ctx.all(
            "SELECT b.* FROM bookings b JOIN trips t ON t.id = b.trip_id "
            "WHERE b.member_id = ? AND t.starts_at > ?", member_id, ctx.now):
        trip = ctx.one("SELECT * FROM trips WHERE id = ?", booking["trip_id"])
        ctx.record(actor, "dropped_out", trip["id"], member_id,
                   was=booking["status"], because="member removed")
        bookings.release(ctx, trip, booking)


def erase(ctx, actor, member_id):
    """Wipe personal details, leaving an anonymous entry in the history."""
    member = _get(ctx, member_id)
    if member["active"]:
        raise Refused(409, "Remove the member first, then erase their details.")
    ctx.run("DELETE FROM login_requests WHERE email_key = ?", member["email_key"])
    ctx.run("DELETE FROM mail WHERE member_id = ?1 OR about_member_id = ?1", member_id)
    ctx.run("UPDATE members SET email = '', email_key = NULL, name = ?, phone = '' WHERE id = ?",
            ERASED, member_id)
    ctx.run("UPDATE bookings SET guests = "
            "(SELECT json_group_array('Guest') FROM json_each(bookings.guests)) "
            "WHERE member_id = ?", member_id)
    ctx.record(actor, "member_erased", member_id=member_id)


def listing(ctx):
    return [{
        "id": m["id"], "email": m["email"], "name": m["name"], "phone": m["phone"],
        "organiser": bool(m["organiser"]), "active": bool(m["active"]),
    } for m in ctx.all("SELECT * FROM members ORDER BY id")]
