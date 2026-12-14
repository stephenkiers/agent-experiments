"""Adding, changing, removing and erasing members."""

from . import auth, bookings, validate
from .errors import Conflict, NotFound

FORMER = "former member"


def get(db, member_id):
    member = None
    if type(member_id) is int and 0 < member_id < 2**62:
        member = db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    if not member:
        raise NotFound("no_member", "There is no such member.")
    return member


def short_name(name):
    """'Mary Olsen' becomes 'Mary O.', the form ordinary members see."""
    if name == FORMER:
        return name
    words = name.split()
    return f"{words[0]} {words[-1][0].upper()}." if len(words) > 1 else name


def listing(db):
    return [{"id": m["id"], "name": m["name"], "email": m["email"], "phone": m["phone"],
             "organiser": bool(m["organiser"]), "active": bool(m["active"])}
            for m in db.execute("SELECT * FROM members ORDER BY id")]


def _other_with_address(db, address, member_id=None):
    return db.execute("SELECT * FROM members WHERE email_key = ? AND id IS NOT ?",
                      (validate.email_key(address), member_id)).fetchone()


def add(app, db, actor_id, body):
    """Add a member. A removed member's address switches their old record back on."""
    address = validate.email(body.get("email"))
    name = validate.text(body.get("name"), "name")
    phone = validate.text(body.get("phone"), "phone", 40, required=False)
    organiser = validate.boolean(body.get("organiser", False), "organiser")
    existing = _other_with_address(db, address)
    if existing and existing["active"]:
        raise Conflict("duplicate_email", "A member with that email address already exists.")
    if existing:
        member_id = existing["id"]
        db.execute("UPDATE members SET name = ?, email = ?, phone = ?, organiser = ?, active = 1"
                   " WHERE id = ?",
                   (name, address, phone or existing["phone"], organiser, member_id))
    else:
        member_id = db.execute(
            "INSERT INTO members (name, email, email_key, phone, organiser) VALUES (?,?,?,?,?)",
            (name, address, validate.email_key(address), phone, organiser)).lastrowid
    app.record(db, actor_id, "member_added", member_id)
    app.mailer.queue(db, "welcome", address, {"name": name}, about_member_id=member_id)
    return member_id


def _check_not_last_organiser(db, member):
    others = db.execute("SELECT COUNT(*) FROM members WHERE organiser = 1 AND active = 1"
                        " AND id != ?", (member["id"],)).fetchone()[0]
    if member["organiser"] and member["active"] and not others:
        raise Conflict("last_organiser", "The club must have at least one organiser.")


def change(app, db, actor_id, member_id, body):
    member = get(db, member_id)
    if member["erased"]:
        raise Conflict("erased", "This member's details have been erased.")
    new = dict(member)
    if "name" in body:
        new["name"] = validate.text(body["name"], "name")
    if "phone" in body:
        new["phone"] = validate.text(body["phone"], "phone", 40, required=False)
    if "email" in body:
        new["email"] = validate.email(body["email"])
        if _other_with_address(db, new["email"], member_id):
            raise Conflict("duplicate_email", "Another member has that email address.")
        new["email_key"] = validate.email_key(new["email"])
    if "organiser" in body:
        new["organiser"] = int(validate.boolean(body["organiser"], "organiser"))
        if new["organiser"] and not member["active"]:
            raise Conflict("not_active", "A removed member can't be an organiser.")
        if not new["organiser"]:
            _check_not_last_organiser(db, member)
            db.execute("DELETE FROM contacts WHERE member_id = ?", (member_id,))
    if new == dict(member):
        return
    db.execute("UPDATE members SET name = ?, phone = ?, email = ?, email_key = ?, organiser = ?"
               " WHERE id = ?", (new["name"], new["phone"], new["email"], new["email_key"],
                                 new["organiser"], member_id))
    if new["email_key"] != member["email_key"]:
        # Links sent to the old address may be in the wrong hands.
        auth.cancel_links(db, member_id)
    app.record(db, actor_id, "member_changed", member_id)


def deactivate(app, db, actor_id, member_id):
    """Switch a member off. Their history stays; they are not emailed."""
    member = get(db, member_id)
    if not member["active"]:
        raise Conflict("already_removed", "That member has already been removed.")
    _check_not_last_organiser(db, member)
    db.execute("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", (member_id,))
    auth.sign_out_everywhere(db, member_id)
    auth.cancel_links(db, member_id)
    db.execute("DELETE FROM contacts WHERE member_id = ?", (member_id,))
    db.execute("UPDATE mail SET gave_up = 1 WHERE recipient = ?", (member["email"],))
    app.record(db, actor_id, "member_removed", member_id)
    upcoming = db.execute(
        "SELECT t.* FROM trips t JOIN bookings b ON b.trip_id = t.id"
        " WHERE b.member_id = ? AND t.cancelled = 0 AND t.starts_at > ?",
        (member_id, app.now())).fetchall()
    for trip in upcoming:
        bookings.remove(app, db, trip, bookings.get_booking(db, trip["id"], member_id), actor_id)


def erase(app, db, actor_id, member_id):
    """Wipe a removed member's details. Trips and history show 'former member'."""
    member = get(db, member_id)
    if member["active"]:
        raise Conflict("still_member", "Remove the member before erasing their details.")
    if member["erased"]:
        raise Conflict("erased", "This member's details have already been erased.")
    db.execute("DELETE FROM mail WHERE about_member_id = ? OR recipient = ?",
               (member_id, member["email"]))
    db.execute("DELETE FROM login_requests WHERE email_key = ?", (member["email_key"],))
    db.execute("UPDATE bookings SET guest_name = 'guest' WHERE member_id = ?"
               " AND guest_name IS NOT NULL", (member_id,))
    db.execute("UPDATE members SET name = ?, email = NULL, email_key = NULL, phone = NULL,"
               " erased = 1 WHERE id = ?", (FORMER, member_id))
    app.record(db, actor_id, "member_erased", member_id)
