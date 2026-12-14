"""Adding, changing and removing members."""

from . import auth, bookings, validate
from .errors import Refused


def seed_first_organiser(tx, address):
    """Only on an empty database: a later removal is not undone by a restart."""
    if not tx.one("SELECT 1 FROM members"):
        address = validate.email(address)
        _insert(tx, address, "Organiser", "", True)


def _insert(tx, address, name, phone, organiser):
    return tx.execute(
        "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?, ?, ?, ?, ?)",
        address, validate.email_key(address), name, phone, organiser,
    ).lastrowid


def get(tx, member_id):
    member = None
    if type(member_id) is int and 0 < member_id < 2**63:
        member = tx.one("SELECT * FROM members WHERE id = ? AND active", member_id)
    if not member:
        raise Refused(404, "No such member")
    return member


def _require_free_email(tx, address, member_id=None):
    other = tx.one(
        "SELECT id FROM members WHERE email_key = ? AND active", validate.email_key(address)
    )
    if other and other["id"] != member_id:
        raise Refused(409, "There is already a member with that email address")


def public(member):
    return {
        "id": member["id"],
        "email": member["email"],
        "name": member["name"],
        "phone": member["phone"],
        "organiser": bool(member["organiser"]),
    }


def everyone(tx):
    rows = tx.all("SELECT * FROM members WHERE active ORDER BY name COLLATE NOCASE, id")
    return [public(row) for row in rows]


def add(tx, body):
    address = validate.email(body.get("email"))
    name = validate.text(body.get("name"), "name", 100)
    phone = validate.text(body.get("phone", ""), "phone", 40, required=False)
    organiser = validate.boolean(body.get("organiser", False), "organiser")
    _require_free_email(tx, address)
    return _insert(tx, address, name, phone, organiser)


def update(tx, actor, member_id, body):
    """Organisers can change anyone; members only their own name and phone."""
    if actor["organiser"]:
        validate.only_fields(body, ("email", "name", "phone", "organiser"))
    elif actor["id"] == member_id:
        validate.only_fields(body, ("name", "phone"))
    else:
        raise Refused(403, "Only an organiser can change another member")
    member = get(tx, member_id)
    changes = public(member)

    if "name" in body:
        changes["name"] = validate.text(body["name"], "name", 100)
    if "phone" in body:
        changes["phone"] = validate.text(body["phone"], "phone", 40, required=False)
    if "email" in body:
        changes["email"] = validate.email(body["email"])
        _require_free_email(tx, changes["email"], member_id)
        if validate.email_key(changes["email"]) != member["email_key"]:
            tx.execute("DELETE FROM login_tokens WHERE member_id = ?", member_id)
    if "organiser" in body:
        changes["organiser"] = validate.boolean(body["organiser"], "organiser")
        if member["organiser"] and not changes["organiser"]:
            _require_another_organiser(tx, member_id)

    tx.execute(
        "UPDATE members SET email = ?, email_key = ?, name = ?, phone = ?, organiser = ? "
        "WHERE id = ?",
        changes["email"], validate.email_key(changes["email"]), changes["name"],
        changes["phone"], changes["organiser"], member_id,
    )


def _require_another_organiser(tx, member_id):
    if not tx.one("SELECT 1 FROM members WHERE organiser AND active AND id != ?", member_id):
        raise Refused(409, "The club must keep at least one organiser")


def remove(tx, member_id):
    """Switch a member off. Past trips keep them; future places are passed on."""
    member = get(tx, member_id)
    if member["organiser"]:
        _require_another_organiser(tx, member_id)
    tx.execute("UPDATE members SET active = 0 WHERE id = ?", member_id)
    auth.forget(tx, member_id)
    bookings.release_all(tx, member_id)
