"""The membership list."""
from . import mail, validate, bookings
from .errors import Refused


def public(row):
    return {
        "id": row["id"], "email": row["email"], "name": row["name"], "phone": row["phone"],
        "organiser": bool(row["organiser"]), "active": bool(row["active"]),
        "hidden": bool(row["hidden"]),
    }


def get(ctx, member_id, active=True):
    row = ctx.one("SELECT * FROM members WHERE id = ?", member_id)
    if row is None or (active and not row["active"]):
        raise Refused(404, "no such member")
    return row


def by_email(ctx, address):
    return ctx.one("SELECT * FROM members WHERE email_key = ?", validate.email_key(address))


def ensure_first_organiser(ctx, address):
    """Make sure the club has an organiser; otherwise nobody could ever add one."""
    if ctx.one("SELECT 1 FROM members WHERE organiser = 1 AND active = 1"):
        return
    address = validate.email({"email": address})
    existing = by_email(ctx, address)
    if existing:
        ctx.run("UPDATE members SET organiser = 1, active = 1 WHERE id = ?", existing["id"])
    else:
        ctx.run(
            "INSERT INTO members (email, email_key, name, organiser) VALUES (?, ?, ?, 1)",
            address, validate.email_key(address), address.partition("@")[0])


def add(ctx, actor, body):
    address = validate.email(body)
    name = validate.text(body, "name")
    phone = validate.text(body, "phone", required=False, limit=40)
    organiser = validate.flag(body, "organiser")
    existing = by_email(ctx, address)
    if existing and existing["active"]:
        raise Refused(409, "there is already a member with that email address")
    if existing:
        # A returning member gets their old record, and so their history, back.
        member_id = existing["id"]
        ctx.run(
            "UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1,"
            " hidden = 0 WHERE id = ?", address, name, phone, organiser, member_id)
        ctx.log(actor, "member_restored", member_id=member_id)
    else:
        member_id = ctx.run(
            "INSERT INTO members (email, email_key, name, phone, organiser)"
            " VALUES (?, ?, ?, ?, ?)",
            address, validate.email_key(address), name, phone, organiser).lastrowid
        ctx.log(actor, "member_added", member_id=member_id,
                detail="as organiser" if organiser else "")
    return member_id


def _keep_an_organiser(ctx, member):
    if member["organiser"] and not ctx.one(
            "SELECT 1 FROM members WHERE organiser = 1 AND active = 1 AND id != ?", member["id"]):
        raise Refused(409, "the club must keep at least one organiser")


def change(ctx, actor, member_id, body):
    """Organisers may change anyone; members only their own name and phone."""
    if not actor["organiser"]:
        if member_id != actor["id"] or set(body) - {"name", "phone"}:
            raise Refused(403, "you can only change your own name and phone number")
    member = get(ctx, member_id)
    changes = {}
    if "name" in body:
        changes["name"] = validate.text(body, "name")
    if "phone" in body:
        changes["phone"] = validate.text(body, "phone", required=False, limit=40)
    if "hidden" in body:
        changes["hidden"] = validate.flag(body, "hidden")
    if "organiser" in body:
        changes["organiser"] = validate.flag(body, "organiser")
        if not changes["organiser"]:
            _keep_an_organiser(ctx, member)
            ctx.run("DELETE FROM trip_contacts WHERE member_id = ?", member_id)
    if "email" in body:
        address = validate.email(body)
        other = by_email(ctx, address)
        if other and other["id"] != member_id:
            raise Refused(409, "that email address belongs to another member record")
        changes["email"] = address
        changes["email_key"] = validate.email_key(address)
        if changes["email_key"] != member["email_key"]:
            ctx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
            mail.withdraw(ctx, member_id=member_id, kinds=("login",))
    changes = {k: v for k, v in changes.items() if v != member[k]}
    if changes:
        # Column names come from the fixed keys above, never from the caller.
        columns = ", ".join(f"{column} = ?" for column in changes)
        ctx.run(f"UPDATE members SET {columns} WHERE id = ?", *changes.values(), member_id)
        ctx.log(actor, "member_changed", member_id=member_id,
                detail=", ".join(sorted(set(changes) - {"email_key"})))


def remove(ctx, actor, member_id):
    """Switch a member off. Their record and past trips are kept."""
    member = get(ctx, member_id)
    _keep_an_organiser(ctx, member)
    ctx.run("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", member_id)
    for table in ("sessions", "login_tokens", "trip_contacts"):
        ctx.run(f"DELETE FROM {table} WHERE member_id = ?", member_id)
    ctx.log(actor, "member_removed", member_id=member_id)
    bookings.release_all(ctx, actor, member_id)
    mail.withdraw(ctx, member_id=member_id)
