"""Adding, changing and removing members."""

from . import auth, bookings, clock, fields
from .errors import Refused


def find(unit, member_id):
    member = unit.one("SELECT * FROM members WHERE id = ?", member_id)
    if not member:
        raise Refused("There is no such member.", 404)
    return member


def listing(unit):
    return [
        {
            "id": m["id"], "email": m["email"], "name": m["name"], "phone": m["phone"],
            "organiser": bool(m["organiser"]),
        }
        for m in unit.all("SELECT * FROM members WHERE active ORDER BY name, id")
    ]


def add(unit, data):
    """Add a member. Re-adding a removed member's email brings back their old record."""
    email = fields.email(data)
    name = fields.text(data, "name")
    phone = fields.text(data, "phone", required=False)
    organiser = fields.flag(data, "organiser")
    existing = unit.one("SELECT * FROM members WHERE email = ?", email)
    if not existing:
        return unit.run(
            "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
            email, name, phone, organiser,
        ).lastrowid
    if existing["active"]:
        raise Refused("A member with that email already exists.")
    unit.run(
        "UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
        email, name, phone, organiser, existing["id"],
    )
    return existing["id"]


def ensure_organiser(unit, email):
    """Create the first organiser. An existing record is left as the club has it,
    unless there is no organiser left at all."""
    member = unit.one("SELECT * FROM members WHERE email = ?", email)
    if not member:
        add(unit, {"email": email, "name": "Organiser", "organiser": True})
    elif not unit.one("SELECT 1 FROM members WHERE organiser AND active"):
        unit.run("UPDATE members SET organiser = 1, active = 1 WHERE id = ?", member["id"])


def _keep_an_organiser(unit, member):
    if member["organiser"] and member["active"]:
        others = unit.one(
            "SELECT 1 FROM members WHERE organiser AND active AND id != ?", member["id"]
        )
        if not others:
            raise Refused("The club must keep at least one organiser.")


def change(unit, member_id, data):
    member = find(unit, member_id)
    if not member["active"]:
        raise Refused("That member has been removed. Add them again first.")
    name = fields.text(data, "name") if "name" in data else member["name"]
    phone = fields.text(data, "phone", required=False) if "phone" in data else member["phone"]
    organiser = fields.flag(data, "organiser") if "organiser" in data else member["organiser"]
    if not organiser:
        _keep_an_organiser(unit, member)
        unit.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    unit.run(
        "UPDATE members SET name = ?, phone = ?, organiser = ? WHERE id = ?",
        name, phone, organiser, member_id,
    )


def remove(unit, member_id):
    """Switch a member off, keeping trip history, and pass on their future places."""
    member = find(unit, member_id)
    if not member["active"]:
        return
    _keep_an_organiser(unit, member)
    unit.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    unit.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    auth.end_access(unit, member_id)
    upcoming = unit.all(
        "SELECT t.id FROM trips t JOIN bookings b ON b.trip_id = t.id "
        "WHERE b.member_id = ? AND t.starts_at > ? AND NOT t.cancelled",
        member_id, clock.stamp(unit.now),
    )
    for trip in upcoming:
        bookings.release(unit, trip["id"], member_id)
