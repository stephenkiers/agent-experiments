"""The club's members. Only organisers add them; leaving switches them off."""
from . import bookings, clock, fields
from .errors import Refused, invalid


def _clean_email(email):
    return "".join(email.split())


def find_by_email(tx, email):
    """Addresses are compared ignoring case and spaces."""
    return tx.one("SELECT * FROM members WHERE email_key = ?", _clean_email(email).lower())


def _email_field(body):
    email = _clean_email(fields.text(body, "email", max_length=254))
    local, _, domain = email.partition("@")
    if not local or not domain or "@" in domain or "," in email or ";" in email:
        raise invalid("'email' must be one email address")
    return email


def get(tx, member_id):
    member = tx.one("SELECT * FROM members WHERE id = ?", member_id)
    if not member:
        raise Refused("There is no such member.", 404)
    return member


def get_active(tx, member_id):
    member = get(tx, member_id)
    if not member["active"]:
        raise Refused("That person is no longer a member.")
    return member


def _insert(tx, email, name, phone, organiser):
    return tx.run("INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?, ?, ?, ?, ?)",
                  email, email.lower(), name, phone, organiser).lastrowid


def ensure_first_organiser(tx, email):
    if not tx.one("SELECT 1 FROM members"):
        email = _clean_email(email)
        _insert(tx, email, email.partition("@")[0], "", True)


def create(tx, body):
    """Adding the address of someone who left brings them back, history and all."""
    email = _email_field(body)
    name = fields.text(body, "name")
    phone = fields.text(body, "phone", max_length=40, allow_empty=True) if "phone" in body else ""
    organiser = fields.boolean(body, "organiser")
    existing = find_by_email(tx, email)
    if not existing:
        return {"id": _insert(tx, email, name, phone, organiser)}
    if existing["active"]:
        raise Refused("There is already a member with that email address.")
    tx.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
           email, name, phone, organiser, existing["id"])
    return {"id": existing["id"]}


def list_all(tx):
    return {"members": [
        {"id": m["id"], "name": m["name"], "email": m["email"], "phone": m["phone"],
         "organiser": bool(m["organiser"]), "active": bool(m["active"])}
        for m in tx.all("SELECT * FROM members ORDER BY name COLLATE NOCASE, id")]}


def _require_another_organiser(tx, member_id):
    if not tx.one("SELECT 1 FROM members WHERE organiser AND active AND id != ?", member_id):
        raise Refused("The club must keep at least one organiser.")


def _stop_being_contact(tx, member_id, actor):
    """Take someone off upcoming trips' contacts, leaving each trip with one."""
    rows = tx.all("SELECT t.id FROM contacts c JOIN trips t ON t.id = c.trip_id "
                  "WHERE c.member_id = ? AND t.starts_at > ?", member_id, clock.stamp(tx.now))
    for trip in rows:
        tx.run("DELETE FROM contacts WHERE trip_id = ? AND member_id = ?", trip["id"], member_id)
        if actor["id"] != member_id and not tx.one("SELECT 1 FROM contacts WHERE trip_id = ?", trip["id"]):
            tx.run("INSERT INTO contacts VALUES (?, ?)", trip["id"], actor["id"])
    for trip in rows:
        if not tx.one("SELECT 1 FROM contacts WHERE trip_id = ?", trip["id"]):
            # They removed themselves: hand over to another organiser.
            tx.run("INSERT INTO contacts SELECT ?, id FROM members "
                   "WHERE organiser AND active AND id != ? ORDER BY id LIMIT 1", trip["id"], member_id)


def update(tx, actor, member_id, body):
    """Members may change their own name and phone; organisers anything."""
    if not actor["organiser"]:
        if actor["id"] != member_id:
            raise Refused("You can only change your own details.", 403)
        if "email" in body or "organiser" in body:
            raise Refused("Ask an organiser to change that.", 403)
    member = get_active(tx, member_id)
    changes = {}
    if "name" in body:
        changes["name"] = fields.text(body, "name")
    if "phone" in body:
        changes["phone"] = fields.text(body, "phone", max_length=40, allow_empty=True)
    if "email" in body:
        email = _email_field(body)
        other = find_by_email(tx, email)
        if other and other["id"] != member_id:
            raise Refused("There is already a member with that email address.")
        changes["email"], changes["email_key"] = email, email.lower()
        if email.lower() != member["email_key"]:
            tx.run("DELETE FROM tokens WHERE member_id = ? AND kind = 'login'", member_id)
    if "organiser" in body:
        changes["organiser"] = fields.boolean(body, "organiser")
        if member["organiser"] and not changes["organiser"]:
            _require_another_organiser(tx, member_id)
            _stop_being_contact(tx, member_id, actor)
    for column, value in changes.items():  # column names are the fixed ones above
        tx.run(f"UPDATE members SET {column} = ? WHERE id = ?", value, member_id)
    return {}


def remove(tx, actor, member_id):
    """Switch a member off: no more logins, future places passed on, history kept."""
    member = get_active(tx, member_id)
    if member["organiser"]:
        _require_another_organiser(tx, member_id)
        _stop_being_contact(tx, member_id, actor)
    tx.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    tx.run("DELETE FROM tokens WHERE member_id = ?", member_id)
    bookings.release_all(tx, member_id)
    return {}
