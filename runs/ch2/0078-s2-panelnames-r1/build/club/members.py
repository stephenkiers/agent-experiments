"""The membership list."""

from . import bookings, mail, validate
from .errors import Refused

ERASED_NAME = "Former member"


def get(tx, member_id):
    member = tx.one("SELECT * FROM members WHERE id = ?", member_id)
    if member is None:
        raise Refused(404, "We can't find that member.")
    return member


def find_by_email(tx, address):
    return tx.one("SELECT * FROM members WHERE email_key = ?", validate.email_key(address))


def public(member):
    return {"id": member["id"], "email": member["email"] or "", "name": member["name"],
            "phone": member["phone"], "organiser": bool(member["organiser"]),
            "active": bool(member["active"])}


def listing(tx):
    return [public(row) for row in tx.all("SELECT * FROM members ORDER BY id")]


def insert(tx, address, name, phone, organiser=False):
    return tx.run(
        "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?, ?, ?, ?, ?)",
        address, validate.email_key(address), name, phone, organiser).lastrowid


def make_first_organiser(tx, address):
    member = find_by_email(tx, address)
    if member is None:
        insert(tx, address, "Organiser", "", organiser=True)
    else:
        tx.run("UPDATE members SET organiser = 1, active = 1 WHERE id = ?", member["id"])


def add(tx, actor, data):
    address = validate.email(data.get("email"))
    name = validate.line(data.get("name"), "name", limit=100)
    phone = validate.line(data.get("phone"), "phone number", limit=50, required=False)
    organiser = validate.flag(data.get("organiser", False), "organiser")
    existing = find_by_email(tx, address)
    if existing is None:
        member_id = insert(tx, address, name, phone, organiser)
    elif existing["active"]:
        raise Refused(409, "There is already a member with that email address.")
    else:  # someone coming back: their old record and history return, their bookings don't
        member_id = existing["id"]
        tx.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1"
               " WHERE id = ?", address, name, phone, organiser, member_id)
    mail.queue(tx, "welcome", to=address, member_id=member_id, name=name)
    tx.record(actor["id"], "member_add", member_id=member_id)
    return member_id


def _keep_an_organiser(tx, member):
    others = tx.one("SELECT 1 FROM members WHERE organiser = 1 AND active = 1 AND id != ?", member["id"])
    if member["organiser"] and member["active"] and not others:
        raise Refused(409, "The club must always have an organiser. Make someone else one first.")


def update(tx, actor, member_id, data):
    member = get(tx, member_id)
    if member["erased"]:
        raise Refused(409, "This member's details have been erased.")
    changes = {}
    if "email" in data:
        address = validate.email(data["email"])
        holder = find_by_email(tx, address)
        if holder is not None and holder["id"] != member_id:
            raise Refused(409, "Another member record already has that email address.")
        if address != member["email"]:
            changes.update(email=address, email_key=validate.email_key(address))
    if "name" in data:
        changes["name"] = validate.line(data["name"], "name", limit=100)
    if "phone" in data:
        changes["phone"] = validate.line(data["phone"], "phone number", limit=50, required=False)
    if "organiser" in data:
        organiser = validate.flag(data["organiser"], "organiser")
        if organiser and not member["active"]:
            raise Refused(409, "Add this person as a member again before making them an organiser.")
        if not organiser:
            _keep_an_organiser(tx, member)
            tx.run("DELETE FROM contacts WHERE member_id = ?", member_id)
        changes["organiser"] = organiser
    changes = {name: value for name, value in changes.items() if value != member[name]}
    for name, value in changes.items():  # names are fixed above, never taken from the request
        tx.run(f"UPDATE members SET {name} = ? WHERE id = ?", value, member_id)
    if "email" in changes:
        tx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)  # sent to the old address
    if changes:
        tx.record(actor["id"], "member_update", member_id=member_id)
    return public(get(tx, member_id))


def _switch_off(tx, member):
    """Sign them out and free their places on trips still to come. They aren't emailed."""
    member_id = member["id"]
    tx.run("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", member_id)
    for table in ("sessions", "login_tokens", "contacts"):
        tx.run(f"DELETE FROM {table} WHERE member_id = ?", member_id)
    tx.run("DELETE FROM mail WHERE member_id = ? AND first_failed_at IS NULL", member_id)
    tx.run("UPDATE mail SET retrying = 0 WHERE member_id = ?", member_id)
    open_trips = tx.all(
        "SELECT t.id FROM trips t JOIN bookings b ON b.trip_id = t.id"
        " WHERE b.member_id = ? AND t.cancelled = 0 AND t.starts_at > ?", member_id, tx.now)
    for row in open_trips:
        bookings.settle(tx, row["id"])
        trip = bookings.get_trip(tx, row["id"])
        bookings.release(tx, trip, bookings.booking_of(tx, row["id"], member_id))
        bookings.settle(tx, row["id"])


def remove(tx, actor, member_id):
    member = get(tx, member_id)
    if not member["active"]:
        raise Refused(409, "This member has already been removed.")
    _keep_an_organiser(tx, member)
    _switch_off(tx, member)
    tx.record(actor["id"], "member_remove", member_id=member_id)


def erase(tx, actor, member_id):
    member = get(tx, member_id)
    if member["erased"]:
        raise Refused(409, "This member's details have already been erased.")
    _keep_an_organiser(tx, member)
    if member["active"]:
        _switch_off(tx, member)
    tx.run("DELETE FROM mail WHERE member_id = ? OR recipient = ?", member_id, member["email"])
    tx.run("DELETE FROM login_requests WHERE email_key = ?", member["email_key"])
    tx.run("UPDATE bookings SET guest_name = ? WHERE member_id = ? AND guest_name IS NOT NULL",
           ERASED_NAME, member_id)
    tx.run("UPDATE members SET email = NULL, email_key = NULL, name = ?, phone = '', erased = 1"
           " WHERE id = ?", ERASED_NAME, member_id)
    tx.record(actor["id"], "member_erase", member_id=member_id)
