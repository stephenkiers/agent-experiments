"""The membership list. Members are switched off, never deleted."""
import re

from . import bookings, notices, places
from .errors import bad_input, conflict, not_found

FORMER = "Former member"


def clean_email(text):
    """The address without any spaces."""
    return "".join(text.split())


def email_key(text):
    return clean_email(text).lower()


def valid_email(address):
    return len(address) <= 254 and bool(re.fullmatch(r"[^@,;<>\x00-\x1f]+@[^@,;<>\x00-\x1f]+",
                                                     address))


def get(ctx, member_id):
    member = ctx.one("SELECT * FROM members WHERE id=?", member_id)
    if not member:
        raise not_found("We can't find that member.")
    return member


def public(member):
    return {"id": member["id"], "email": member["email"] or FORMER, "name": member["name"],
            "phone": member["phone"], "organiser": bool(member["organiser"]),
            "active": bool(member["active"])}


def everyone(ctx):
    return [public(row) for row in ctx.all("SELECT * FROM members ORDER BY id")]


def insert(ctx, email, name, phone, organiser):
    return ctx.run(
        "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?,?,?,?,?)",
        email, email_key(email), name, phone, int(organiser)).lastrowid


def add(ctx, actor_id, email, name, phone, organiser):
    """Add a member, or switch a removed one back on (without old bookings)."""
    old = ctx.one("SELECT * FROM members WHERE email_key=?", email_key(email))
    if old and old["active"]:
        raise conflict("There is already a member with that email address.")
    if old:
        member_id = old["id"]
        ctx.run("UPDATE members SET email=?, name=?, phone=?, organiser=?, active=1 WHERE id=?",
                email, name, phone, int(organiser), member_id)
    else:
        member_id = insert(ctx, email, name, phone, organiser)
    ctx.record(actor_id, "member_add", member_id)
    notices.queue(ctx, "welcome", email, {"member_name": name}, member_id=member_id)
    return member_id


def _keep_an_organiser(ctx, member):
    if member["active"] and member["organiser"] and not ctx.one(
            "SELECT 1 FROM members WHERE active=1 AND organiser=1 AND id<>?", member["id"]):
        raise conflict("The club must have at least one organiser. "
                       "Make someone else an organiser first.")


def _drop_contact(ctx, member_id):
    ctx.run("DELETE FROM trip_contacts WHERE member_id=?", member_id)


def update(ctx, actor_id, member_id, fields):
    member = get(ctx, member_id)
    if not member["active"]:  # Removed, which includes erased.
        raise not_found("We can't find that member.")
    if "organiser" in fields and not fields["organiser"]:
        _keep_an_organiser(ctx, member)
        _drop_contact(ctx, member_id)
    if "email" in fields:
        key = email_key(fields["email"])
        if ctx.one("SELECT 1 FROM members WHERE email_key=? AND id<>?", key, member_id):
            raise conflict("That email address belongs to another member or a removed one.")
        if key != member["email_key"]:
            # Links sent to the old address stop working.
            ctx.run("DELETE FROM login_tokens WHERE member_id=?", member_id)
            ctx.run("DELETE FROM mail WHERE member_id=? AND kind='login'", member_id)
        ctx.run("UPDATE members SET email=?, email_key=? WHERE id=?",
                fields["email"], key, member_id)
        ctx.run("UPDATE mail SET to_address=? WHERE member_id=?", fields["email"], member_id)
    for column in ("name", "phone", "organiser"):
        if column in fields:
            # The column names come from the fixed list above.
            ctx.run("UPDATE members SET %s=? WHERE id=?" % column, fields[column], member_id)
    ctx.record(actor_id, "member_update", member_id)
    return public(get(ctx, member_id))


def _switch_off(ctx, actor_id, member):
    """Log them out and free their places on trips still to come."""
    member_id = member["id"]
    ctx.run("UPDATE members SET active=0, organiser=0 WHERE id=?", member_id)
    for table in ("sessions", "login_tokens"):
        ctx.run("DELETE FROM %s WHERE member_id=?" % table, member_id)
    _drop_contact(ctx, member_id)
    upcoming = ctx.all(
        "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id=t.id"
        " WHERE b.member_id=? AND t.starts_at>?", member_id, ctx.now)
    for trip in upcoming:
        ctx.run("DELETE FROM bookings WHERE trip_id=? AND member_id=?", trip["id"], member_id)
        notices.discard(ctx, trip["id"], member_id)
        ctx.record(actor_id, "dropout", member_id, trip["id"])
        places.allocate(ctx, bookings.get_trip(ctx, trip["id"]))
    ctx.run("DELETE FROM mail WHERE member_id=?", member_id)


def remove(ctx, actor_id, member_id):
    member = get(ctx, member_id)
    if not member["active"]:
        raise conflict("This member has already been removed.")
    _keep_an_organiser(ctx, member)
    ctx.record(actor_id, "member_remove", member_id)
    _switch_off(ctx, actor_id, member)


def erase(ctx, actor_id, member_id):
    """Remove someone's personal details, leaving an unnamed entry in history."""
    member = get(ctx, member_id)
    _keep_an_organiser(ctx, member)
    ctx.record(actor_id, "member_erase", member_id)
    if member["active"]:
        _switch_off(ctx, actor_id, member)
    ctx.run("DELETE FROM login_requests WHERE email_key=?", member["email_key"])
    ctx.run("DELETE FROM mail WHERE member_id=? OR about_id=?", member_id, member_id)
    ctx.run("UPDATE members SET email=NULL, email_key=NULL, name=?, phone='', erased=1"
            " WHERE id=?", FORMER, member_id)
    ctx.run("UPDATE bookings SET guest_name=? WHERE member_id=? AND guest_name IS NOT NULL",
            FORMER, member_id)


def ensure_first_organiser(ctx, address):
    """Make sure somebody can run the club. Does nothing if an organiser exists."""
    if ctx.one("SELECT 1 FROM members WHERE active=1 AND organiser=1"):
        return
    address = clean_email(address or "")
    if not valid_email(address):
        raise bad_input("Set ORGANISER_EMAIL to the first organiser's email address.")
    old = ctx.one("SELECT id FROM members WHERE email_key=?", email_key(address))
    if old:
        ctx.run("UPDATE members SET active=1, organiser=1 WHERE id=?", old["id"])
    else:
        insert(ctx, address, "Organiser", "", True)
