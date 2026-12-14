"""Adding, changing and removing members."""
from . import audit, bookings, mailer, validate
from .errors import bad_input, clash, not_found


def get(tx, member_id):
    row = tx.one("SELECT * FROM members WHERE id = ?", member_id)
    if row is None:
        raise not_found("There is no such member.")
    return row


def active(tx, member_id):
    if type(member_id) is not int or not 0 < member_id < 2**63:
        raise bad_input("member_id must be a member's number.")
    member = get(tx, member_id)
    if not member["active"]:
        raise clash("member_removed", "That person is no longer a member.")
    return member


def by_email(tx, address):
    return tx.one("SELECT * FROM members WHERE email_key = ?", validate.email_key(address))


def listing(tx):
    return [{"id": m["id"], "email": m["email"], "name": m["name"], "phone": m["phone"],
             "organiser": bool(m["organiser"]), "active": bool(m["active"])}
            for m in tx.all("SELECT * FROM members ORDER BY name COLLATE NOCASE, id")]


def add(tx, actor, body):
    """Add a member. Re-adding a removed member's address switches their old record back on."""
    address = validate.email(body.get("email"))
    name = validate.text(body.get("name"), "name", 100)
    phone = validate.text(body.get("phone", ""), "phone", 50, allow_empty=True)
    organiser = validate.boolean(body.get("organiser", False), "organiser")
    old = by_email(tx, address)
    if old and old["active"]:
        raise clash("duplicate_email", "There is already a member with that email address.")
    values = (address, validate.email_key(address), name, phone, organiser)
    if old:
        tx.run("UPDATE members SET email = ?, email_key = ?, name = ?, phone = ?, "
               "organiser = ?, active = 1 WHERE id = ?", *values, old["id"])
        member_id = old["id"]
    else:
        member_id = tx.run("INSERT INTO members (email, email_key, name, phone, organiser) "
                           "VALUES (?, ?, ?, ?, ?)", *values).lastrowid
    audit.record(tx, "member_added", by=actor, member=get(tx, member_id))
    return member_id


def change(tx, actor, member_id, body):
    member = get(tx, member_id)
    new = {key: member[key] for key in ("email", "name", "phone", "organiser")}
    if "email" in body:
        new["email"] = validate.email(body["email"])
        other = by_email(tx, new["email"])
        if other and other["id"] != member_id:
            raise clash("duplicate_email", "Another member has, or had, that email address.")
    if "name" in body:
        new["name"] = validate.text(body["name"], "name", 100)
    if "phone" in body:
        new["phone"] = validate.text(body["phone"], "phone", 50, allow_empty=True)
    if "organiser" in body:
        new["organiser"] = int(validate.boolean(body["organiser"], "organiser"))
        if new["organiser"] and not member["active"]:
            raise clash("member_removed", "Add this person again before making them an organiser.")
        if member["organiser"] and not new["organiser"]:
            _require_another_organiser(tx, member)
            tx.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    if all(new[key] == member[key] for key in new):
        return
    tx.run("UPDATE members SET email = ?, email_key = ?, name = ?, phone = ?, organiser = ? "
           "WHERE id = ?", new["email"], validate.email_key(new["email"]), new["name"],
           new["phone"], new["organiser"], member_id)
    if new["email"] != member["email"]:
        tx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
        mailer.readdress(tx, member_id, new["email"])
    audit.record(tx, "member_changed", by=actor, member=get(tx, member_id))


def remove(tx, actor, member_id):
    """Switch a member off: signed out, off future trips and contact lists, but kept on record."""
    member = get(tx, member_id)
    if not member["active"]:
        return
    if member["organiser"]:
        _require_another_organiser(tx, member)
    tx.run("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", member_id)
    for table in ("sessions", "login_tokens", "contacts"):
        tx.run(f"DELETE FROM {table} WHERE member_id = ?", member_id)
    audit.record(tx, "member_removed", by=actor, member=member)

    trips = tx.all("SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id "
                   "WHERE b.member_id = ? AND t.cancelled = 0 AND t.starts_at > ? "
                   "ORDER BY t.starts_at", member_id, tx.now)
    for trip in trips:
        booking = bookings.get(tx, trip["id"], member_id)
        free = bookings.free_places(tx, trip)
        bookings.remove(tx, trip, member)
        audit.record(tx, "dropped_out", by=actor, member=member, trip_id=trip["id"])
        dropped = [member["name"]] if booking["status"] == "going" else []
        bookings.settle(tx, trip["id"], free_before=free, dropped=dropped)
    mailer.withdraw(tx, "member_id = ?", member_id)  # they get no email about leaving


def _require_another_organiser(tx, member):
    if not tx.one("SELECT 1 FROM members WHERE organiser = 1 AND active = 1 AND id != ?",
                  member["id"]):
        raise clash("last_organiser", "The club must have at least one organiser.")
