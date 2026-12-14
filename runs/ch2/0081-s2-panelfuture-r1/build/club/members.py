"""Adding, changing and removing members."""
from . import bookings, validate
from .db import insert, log, update
from .errors import Refused


def get(tx, member_id):
    member = tx.one("SELECT * FROM members WHERE id = ? AND active", member_id)
    if member is None:
        raise Refused("There is no such member.", 404)
    return member


def by_address(tx, email):
    return tx.one("SELECT * FROM members WHERE email_key = ?", email.lower())


def public(member):
    return {"id": member["id"], "name": member["name"], "email": member["email"],
            "phone": member["phone"], "organiser": bool(member["organiser"]),
            "active": bool(member["active"])}


def add(tx, body, actor_id):
    email = validate.address(body.get("email"))
    values = dict(
        email=email, email_key=email.lower(),
        name=validate.text(body.get("name"), "A name"),
        phone=validate.text(body.get("phone", ""), "The phone number", 40, required=False),
        organiser=int(validate.flag(body.get("organiser", False), "organiser")), active=1)
    old = by_address(tx, email)
    if old and old["active"]:
        raise Refused("A member with that email address already exists.")
    if old:  # someone coming back keeps their history
        member_id = old["id"]
        update(tx.conn, "members", member_id, **values)
    else:
        member_id = insert(tx.conn, "members", **values)
    log(tx, actor_id, "member_restored" if old else "member_added", member_id=member_id,
        organiser=bool(values["organiser"]))
    return member_id


def _require_another_organiser(tx, member):
    if member["organiser"] and not tx.one(
            "SELECT 1 FROM members WHERE organiser AND active AND id != ?", member["id"]):
        raise Refused("The club must have at least one organiser.")


def change(tx, member_id, body, actor_id):
    member = get(tx, member_id)
    values = {}
    if "name" in body:
        values["name"] = validate.text(body["name"], "A name")
    if "phone" in body:
        values["phone"] = validate.text(body["phone"], "The phone number", 40, required=False)
    if "email" in body:
        email = validate.address(body["email"])
        other = by_address(tx, email)
        if other and other["id"] != member_id:
            raise Refused("Another member, past or present, has that email address.")
        values.update(email=email, email_key=email.lower())
    if "organiser" in body:
        values["organiser"] = int(validate.flag(body["organiser"], "organiser"))
    changed = {k: v for k, v in values.items() if member[k] != v}
    if not changed:
        return
    if changed.get("organiser") == 0:
        _require_another_organiser(tx, member)
        tx.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    if "email_key" in changed:  # whoever had the old address must not stay logged in
        end_logins(tx, member_id)
    update(tx.conn, "members", member_id, **changed)
    log(tx, actor_id, "member_changed", member_id=member_id,
        changes={k: [member[k], v] for k, v in changed.items() if k != "email_key"})


def end_logins(tx, member_id):
    """Log someone out everywhere, and stop login links already sent to them from working."""
    tx.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    tx.run("DELETE FROM login_links WHERE member_id = ?", member_id)


def deactivate(tx, member_id, actor_id):
    """Switch a member off. Their record and past trips are kept; no email is sent to them."""
    member = get(tx, member_id)
    _require_another_organiser(tx, member)
    update(tx.conn, "members", member_id, active=0)
    end_logins(tx, member_id)
    tx.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    log(tx, actor_id, "member_removed", member_id=member_id)
    for trip in tx.all("SELECT * FROM trips WHERE NOT cancelled AND starts_at > ?", tx.now_text):
        booking = bookings.find(tx, trip["id"], member_id)
        if booking:
            bookings.remove(tx, trip, booking, actor_id, "place_freed_member_removed")
