"""The membership list. Only organisers change it."""
from . import bookings, fields
from .errors import Refused


def email_key(email):
    """Addresses are compared ignoring case and spaces."""
    return "".join(email.split()).casefold()


def _email(value):
    address = "".join(fields.text(value, "Email", 254).split())
    local, at, domain = address.rpartition("@")
    if not (local and at and domain) or any(c in address for c in ",;<>"):
        raise Refused("That doesn't look like an email address.", 400)
    return address


def public_member(member):
    return {"member_id": member["id"], "organiser": bool(member["organiser"])}


def listing(tx):
    return [{"id": m["id"], "email": m["email"], "name": m["name"], "phone": m["phone"],
             "organiser": bool(m["organiser"]), "active": bool(m["active"])}
            for m in tx.all("SELECT * FROM members ORDER BY name COLLATE NOCASE, id")]


def get_active(tx, member_id):
    member = tx.one("SELECT * FROM members WHERE id = ? AND active = 1", member_id)
    if not member:
        raise Refused("There is no such member.", 404)
    return member


def create_first_organiser(tx, email):
    if tx.one("SELECT 1 FROM members"):
        return
    address = _email(email)
    tx.run("INSERT INTO members (email, email_key, name, organiser) VALUES (?, ?, 'Organiser', 1)",
           address, email_key(address))


def add(tx, actor, body):
    address = _email(body.get("email"))
    name = fields.text(body.get("name"), "Name", 100)
    phone = fields.text(body.get("phone"), "Phone", 50, required=False)
    organiser = fields.flag(body.get("organiser", False), "organiser")
    existing = tx.one("SELECT * FROM members WHERE email_key = ?", email_key(address))
    if existing and existing["active"]:
        raise Refused("There is already a member with that email address.")
    if existing:  # someone coming back: same record, same history
        tx.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
               address, name, phone, organiser, existing["id"])
        member_id = existing["id"]
    else:
        member_id = tx.run(
            "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?,?,?,?,?)",
            address, email_key(address), name, phone, organiser).lastrowid
    tx.log(actor, "member_added_back" if existing else "member_added", member_id=member_id,
           details="as organiser" if organiser else "")
    return member_id


def _keep_an_organiser(tx, member):
    others = tx.one("SELECT COUNT(*) FROM members WHERE organiser = 1 AND active = 1 AND id != ?",
                    member["id"])[0]
    if member["organiser"] and not others:
        raise Refused("The club must always have at least one organiser.")


def edit(tx, actor, member_id, body):
    member = get_active(tx, member_id)
    changes = {}
    if "email" in body:
        address = _email(body["email"])
        clash = tx.one("SELECT 1 FROM members WHERE email_key = ? AND id != ?", email_key(address), member_id)
        if clash:
            raise Refused("That email address belongs to another member (possibly a removed one).")
        changes.update(email=address, email_key=email_key(address))
    if "name" in body:
        changes["name"] = fields.text(body["name"], "Name", 100)
    if "phone" in body:
        changes["phone"] = fields.text(body["phone"], "Phone", 50, required=False)
    if "organiser" in body:
        changes["organiser"] = fields.flag(body["organiser"], "organiser")
        if not changes["organiser"]:
            _keep_an_organiser(tx, member)
            tx.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    changed = [key for key, value in changes.items() if member[key] != value and key != "email_key"]
    if not changed:
        return
    if "email" in changed:
        tx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)  # sent to the old address
    assignments = ", ".join(f"{key} = ?" for key in changes)  # keys are our own, never the caller's
    tx.run(f"UPDATE members SET {assignments} WHERE id = ?", *changes.values(), member_id)
    tx.log(actor, "member_edited", member_id=member_id,
           details="; ".join(f"{key}: {member[key]} -> {changes[key]}" for key in changed))


def remove(tx, actor, member_id):
    member = get_active(tx, member_id)
    _keep_an_organiser(tx, member)
    tx.run("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", member_id)
    tx.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    tx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
    tx.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    tx.log(actor, "member_removed", member_id=member_id)
    bookings.release_all(tx, actor, member)
