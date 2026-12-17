"""Adding, changing, switching off and erasing members."""
from . import bookings, validate
from .errors import Refused

FORMER = "Former member"


def public(member):
    return {"id": member["id"], "name": member["name"], "email": member["email"],
            "phone": member["phone"], "organiser": bool(member["organiser"])}


def index(club):
    return [{**public(m), "active": bool(m["active"])}
            for m in club.db.all("SELECT * FROM members ORDER BY id")]


def _check_not_last_organiser(club, member):
    if member["active"] and member["organiser"]:
        others = club.db.one("SELECT COUNT(*) AS n FROM members "
                             "WHERE active = 1 AND organiser = 1 AND id != ?", member["id"])["n"]
        if not others:
            raise Refused("last_organiser", "The club must always have at least one organiser.")


def _with_email(club, address):
    return club.db.one("SELECT * FROM members WHERE email_key = ?", validate.email_key(address))


def add(club, actor, data):
    address = validate.email(data.get("email"))
    values = {
        "name": validate.text(data.get("name"), "A name"),
        "email": address,
        "email_key": validate.email_key(address),
        "phone": validate.text(data.get("phone"), "The phone number", required=False, limit=50),
        "organiser": int(validate.flag(data.get("organiser", False), "organiser")),
        "active": 1,
    }
    existing = _with_email(club, address)
    if existing is None:
        member_id = club.db.insert("members", **values)
    elif existing["active"]:
        raise Refused("email_taken", "A member with that email address already exists.")
    else:  # someone coming back keeps their record and history
        member_id = existing["id"]
        for column, value in values.items():
            club.db.run(f"UPDATE members SET {column} = ? WHERE id = ?", value, member_id)
    club.record(actor, "member_added", member_id=member_id)
    return member_id


def change(club, actor, member_id, data):
    """Change name, phone, email or organiser. The caller decides who may change what."""
    member = club.member(member_id)
    if member["erased"]:
        raise Refused("not_found", "That member's details have been erased.")
    updates = {}
    if "name" in data:
        updates["name"] = validate.text(data["name"], "A name")
    if "phone" in data:
        updates["phone"] = validate.text(data["phone"], "The phone number", required=False, limit=50)
    if "email" in data:
        address = validate.email(data["email"])
        holder = _with_email(club, address)
        if holder is not None and holder["id"] != member_id:
            raise Refused("email_taken", "Another member record already has that email address.")
        updates["email"] = address
        updates["email_key"] = validate.email_key(address)
    if "organiser" in data:
        updates["organiser"] = int(validate.flag(data["organiser"], "organiser"))
        if not updates["organiser"]:
            _check_not_last_organiser(club, member)
    if not updates:
        return
    for column, value in updates.items():
        club.db.run(f"UPDATE members SET {column} = ? WHERE id = ?", value, member_id)
    if updates.get("email_key", member["email_key"]) != member["email_key"]:
        # Links sent to the old address must not work any more.
        club.db.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
    if updates.get("organiser") == 0:
        club.db.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    club.record(actor, "member_changed", member_id=member_id)


def _deactivate(club, member):
    """Log them out, free their future places and stop their mail."""
    _check_not_last_organiser(club, member)
    member_id = member["id"]
    club.db.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    for table in ("sessions", "login_tokens", "contacts"):
        club.db.run(f"DELETE FROM {table} WHERE member_id = ?", member_id)
    club.db.run("DELETE FROM mail WHERE member_id = ? AND gave_up = 0", member_id)
    for trip in club.db.all("SELECT * FROM trips WHERE cancelled = 0"):
        if not club.started(trip):
            bookings.release(club, trip, member)


def switch_off(club, actor, member_id):
    member = club.member(member_id)
    if member["active"]:
        _deactivate(club, member)
        club.record(actor, "member_switched_off", member_id=member_id)


def erase(club, actor, member_id):
    member = club.member(member_id)
    if member["erased"]:
        return
    if member["active"]:
        _deactivate(club, member)
    club.db.run("DELETE FROM mail WHERE member_id = ? OR to_addr = ?", member_id, member["email"])
    club.db.run("DELETE FROM login_requests WHERE email_key = ?", member["email_key"])
    club.db.run("UPDATE bookings SET guest_name = 'Guest' "
                "WHERE member_id = ? AND guest_name IS NOT NULL", member_id)
    club.db.run("UPDATE members SET name = ?, email = NULL, email_key = NULL, phone = '', "
                "organiser = 0, erased = 1 WHERE id = ?", FORMER, member_id)
    club.record(actor, "member_erased", member_id=member_id)
