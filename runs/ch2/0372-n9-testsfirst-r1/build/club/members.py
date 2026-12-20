"""Members: adding, changing, removing and erasing."""
from . import auth, bookings, clock, fields, waitlist
from .errors import Refused

FORMER = "Former member"


def find(ctx, member_id):
    member = ctx.member(member_id)
    if member is None:
        raise Refused(404, "There is no such member.")
    return member


def public(member):
    return {"id": member["id"], "email": member["email"], "name": member["name"],
            "phone": member["phone"], "organiser": bool(member["organiser"]),
            "active": bool(member["active"])}


def everyone(ctx):
    return {"members": [public(m) for m in ctx.all("SELECT * FROM members ORDER BY id")]}


def by_email(ctx, address):
    return ctx.one("SELECT * FROM members WHERE email_key = ?", fields.email_key(address))


def insert(ctx, address, name, phone, organiser):
    return ctx.run(
        "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?, ?, ?, ?, ?)",
        address, fields.email_key(address), name, phone, organiser).lastrowid


def add(ctx, actor, body):
    address = fields.email(body)
    name = fields.line(body, "name", "the member's name")
    phone = fields.text(body, "phone", "the phone number as text", required=False)
    organiser = fields.flag(body, "organiser")
    old = by_email(ctx, address)
    if old is None:
        member_id = insert(ctx, address, name, phone, organiser)
    elif old["active"]:
        raise Refused(409, "There is already a member with that email address.")
    else:   # switch the old record back on, history and all
        member_id = old["id"]
        ctx.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1"
                " WHERE id = ?", address, name, phone, organiser, member_id)
    ctx.log("member_add", actor["id"], member_id)
    ctx.email(ctx.member(member_id), "welcome")
    return {"id": member_id}


def _keep_an_organiser(ctx, member):
    if member["organiser"] and member["active"] and ctx.one(
            "SELECT COUNT(*) FROM members WHERE organiser = 1 AND active = 1")[0] <= 1:
        raise Refused(409, "The club must have at least one organiser, "
                           "so please make someone else an organiser first.")


def update(ctx, member_id, actor, body):
    member = find(ctx, member_id)
    if not member["active"]:   # erased members are removed ones too
        raise Refused(404, "There is no such member.")
    new = public(member)
    if "email" in body:
        new["email"] = fields.email(body)
        other = by_email(ctx, new["email"])
        if other is not None and other["id"] != member_id:
            raise Refused(409, "There is already a member with that email address.")
    if "name" in body:
        new["name"] = fields.line(body, "name", "the member's name")
    if "phone" in body:
        new["phone"] = fields.text(body, "phone", "the phone number as text", required=False)
    if "organiser" in body:
        new["organiser"] = fields.flag(body, "organiser")
        if not new["organiser"] and member["organiser"]:
            _keep_an_organiser(ctx, member)
            ctx.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    key = fields.email_key(new["email"])
    if key != member["email_key"]:   # links sent to the old address stop working
        ctx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
        ctx.run("DELETE FROM mail WHERE recipient = ? AND kind = 'login'", member["email"])
    # Mail still waiting to be sent follows them; what was given up on stays as it was.
    ctx.run("UPDATE mail SET recipient = ? WHERE recipient = ? AND retrying = 1",
            new["email"], member["email"])
    ctx.run("UPDATE members SET email = ?, email_key = ?, name = ?, phone = ?, organiser = ?"
            " WHERE id = ?", new["email"], key, new["name"], new["phone"], new["organiser"],
            member_id)
    ctx.log("member_update", actor["id"], member_id)
    return public(ctx.member(member_id))


def _switch_off(ctx, actor, member):
    """No more logging in, and no more places on trips that haven't started."""
    _keep_an_organiser(ctx, member)
    ctx.run("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", member["id"])
    auth.forget(ctx, member["id"])
    ctx.run("DELETE FROM contacts WHERE member_id = ?", member["id"])
    theirs = ctx.all(
        "SELECT b.* FROM bookings b JOIN trips t ON t.id = b.trip_id"
        " WHERE b.member_id = ? AND t.starts_at > ?", member["id"], clock.stamp(ctx.now))
    for booking in theirs:
        trip = ctx.trip(booking["trip_id"])
        ctx.run("DELETE FROM bookings WHERE id = ?", booking["id"])
        if trip["cancelled"]:
            continue
        ctx.log("dropout", actor["id"], member["id"], trip["id"])
        if booking["status"] == "going":
            bookings.tell_contacts_of_late_dropout(ctx, trip, member)
        waitlist.settle(ctx, trip["id"])


def remove(ctx, member_id, actor):
    member = find(ctx, member_id)
    if not member["active"]:
        raise Refused(409, "This member has already been removed.")
    ctx.log("member_remove", actor["id"], member_id)
    _switch_off(ctx, actor, member)
    return {}


def erase(ctx, member_id, actor):
    """Forget who someone was, keeping an unnamed entry in the history."""
    member = find(ctx, member_id)
    ctx.log("member_erase", actor["id"], member_id)
    if member["active"]:
        _switch_off(ctx, actor, member)
    ctx.run("UPDATE members SET email = '', email_key = NULL, name = ?, phone = '', erased = 1"
            " WHERE id = ?", FORMER, member_id)
    ctx.run("UPDATE bookings SET guest_name = ? WHERE member_id = ? AND guest_name IS NOT NULL",
            FORMER, member_id)
    ctx.run("DELETE FROM mail WHERE recipient = ?", member["email"])
    ctx.run("DELETE FROM login_requests WHERE email_key = ?", member["email_key"])
    return {}


def history(ctx):
    def who(row_id, address, erased):
        if row_id is None:
            return None
        return FORMER if erased else address

    rows = ctx.all(
        "SELECT l.*, a.email AS by_email, a.erased AS by_erased, m.email AS member_email,"
        " m.erased AS member_erased FROM log l"
        " LEFT JOIN members a ON a.id = l.actor_id"
        " LEFT JOIN members m ON m.id = l.member_id ORDER BY l.id")
    return {"log": [{"at": r["at"], "by": who(r["actor_id"], r["by_email"], r["by_erased"]),
                     "action": r["action"],
                     "member": who(r["member_id"], r["member_email"], r["member_erased"]),
                     "trip_id": r["trip_id"]} for r in rows]}
