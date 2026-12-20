"""Adding, changing and switching off members. Writers hold a transaction."""
from . import bookings, validate
from .clock import stamp
from .errors import Refused, not_found


def get(club, member_id):
    member = club.db.one("SELECT * FROM members WHERE id = ?", member_id)
    if member is None:
        raise not_found("member")
    return member


def listing(club):
    return [{"id": m["id"], "name": m["name"], "email": m["email"], "phone": m["phone"],
             "organiser": bool(m["organiser"]), "active": bool(m["active"])}
            for m in club.db.all("SELECT * FROM members ORDER BY id")]


def _check_email_free(club, address, member_id=None):
    other = club.db.one("SELECT id, active FROM members WHERE email_key = ?",
                        validate.email_key(address))
    if other and other["id"] != member_id:
        # A removed member's record keeps its address, so that adding it again restores them.
        raise Refused("email_taken", "Another member already has that email address."
                      if other["active"] else "A removed member has that email address.")


def add(club, actor, data):
    """A switched-off member with the same address is switched back on, history and all."""
    address = validate.email(data)
    name = validate.text(data, "name")
    phone = validate.text(data, "phone", required=False, limit=50)
    organiser = validate.flag(data, "organiser")
    key = validate.email_key(address)
    old = club.db.one("SELECT * FROM members WHERE email_key = ?", key)
    if old and old["active"]:
        raise Refused("email_taken", "Another member already has that email address.")
    if old:
        member_id = old["id"]
        club.db.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1 "
                    "WHERE id = ?", address, name, phone, organiser, member_id)
    else:
        member_id = club.db.run(
            "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?, ?, ?, ?, ?)",
            address, key, name, phone, organiser).lastrowid
    club.record("member_added", actor, get(club, member_id))
    club.mail.queue("welcome", address, {"name": name})
    return member_id


def _check_not_last_organiser(club, member):
    if member["organiser"] and member["active"] and not club.db.one(
            "SELECT 1 FROM members WHERE organiser AND active AND id != ?", member["id"]):
        raise Refused("last_organiser", "The club must keep at least one organiser.")


def change(club, actor, member_id, data):
    member = get(club, member_id)
    if not member["active"]:
        raise not_found("member")
    address, name, phone = member["email"], member["name"], member["phone"]
    organiser = bool(member["organiser"])
    if "email" in data:
        address = validate.email(data)
        _check_email_free(club, address, member_id)
    if "name" in data:
        name = validate.text(data, "name")
    if "phone" in data:
        phone = validate.text(data, "phone", required=False, limit=50)
    if "organiser" in data:
        organiser = validate.flag(data, "organiser")
    if member["organiser"] and not organiser:
        _check_not_last_organiser(club, member)
        club.db.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    if (address, name, phone, organiser) == (
            member["email"], member["name"], member["phone"], bool(member["organiser"])):
        return
    if validate.email_key(address) != member["email_key"]:
        # Links already sent to the old address stop working.
        club.db.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
    club.db.run("UPDATE members SET email = ?, email_key = ?, name = ?, phone = ?, organiser = ? "
                "WHERE id = ?", address, validate.email_key(address), name, phone, organiser,
                member_id)
    club.record("member_changed", actor, get(club, member_id))


def switch_off(club, actor, member_id):
    """Kept for the history, but logged out and taken off trips that have not started."""
    member = get(club, member_id)
    if not member["active"]:
        return
    _check_not_last_organiser(club, member)
    club.db.run("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", member_id)
    for table in ("sessions", "login_tokens", "contacts"):
        club.db.run(f"DELETE FROM {table} WHERE member_id = ?", member_id)
    club.record("member_removed", actor, member)
    future = club.db.all(
        "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id "
        "WHERE b.member_id = ? AND t.starts_at > ? AND NOT t.cancelled ORDER BY t.starts_at",
        member_id, stamp(club.clock.now()))
    for trip in future:
        bookings.remove(club, trip, bookings.find(club, trip["id"], member_id), member, actor)
