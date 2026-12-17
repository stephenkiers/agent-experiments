"""Members: adding, changing, switching off and erasing."""
from . import bookings, validate
from .errors import Refused

FORMER = "Former member"


def get(app, member_id):
    row = app.db.one("SELECT * FROM members WHERE id = ?", member_id)
    if row is None:
        raise Refused("not_found", "There is no such member.")
    return row


def find_active(app, address):
    return app.db.one("SELECT * FROM members WHERE email_key = ? AND active = 1",
                      validate.email_key(address))


def display_name(member):
    return FORMER if member["erased"] else member["name"]


def short_name(member):
    """'Mary O.' - what other members see."""
    words = display_name(member).split()
    if member["erased"] or len(words) < 2:
        return " ".join(words)
    return f"{words[0]} {words[-1][0].upper()}."


def profile(member):
    return {"id": member["id"], "name": display_name(member), "email": member["email"],
            "phone": member["phone"], "organiser": bool(member["organiser"])}


def listing(app):
    return [{**profile(row), "active": bool(row["active"])}
            for row in app.db.all("SELECT * FROM members ORDER BY id")]


def add(app, actor, data):
    address = validate.email(data.get("email"))
    name = validate.line(data.get("name"), "name")
    phone = validate.line(data.get("phone"), "phone number", required=False, limit=50)
    organiser = int(validate.flag(data.get("organiser", False), "organiser"))
    key = validate.email_key(address)

    existing = app.db.one("SELECT * FROM members WHERE email_key = ?", key)
    if existing and existing["active"]:
        raise Refused("email_taken", "There is already a member with that email address.")
    if existing:
        # Coming back: same record and history; old bookings are not restored.
        member_id = existing["id"]
        app.db.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1"
                   " WHERE id = ?", address, name, phone, organiser, member_id)
    else:
        member_id = app.db.run(
            "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?, ?, ?, ?, ?)",
            address, key, name, phone, organiser).lastrowid
    app.record(actor, "member_added", member_id=member_id)
    return member_id


def _keep_an_organiser(app, member):
    if member["organiser"] and member["active"]:
        others = app.db.one("SELECT COUNT(*) FROM members WHERE organiser = 1 AND active = 1"
                            " AND id != ?", member["id"])[0]
        if not others:
            raise Refused("last_organiser", "The club must always have an organiser.")


def change(app, actor, member_id, data):
    """Change any of name, phone, email and organiser."""
    member = get(app, member_id)
    if member["erased"]:
        raise Refused("not_found", "That member has been erased.")
    new = {}
    if "name" in data:
        new["name"] = validate.line(data["name"], "name")
    if "phone" in data:
        new["phone"] = validate.line(data["phone"], "phone number", required=False, limit=50)
    if "email" in data:
        new["email"] = validate.email(data["email"])
        new["email_key"] = validate.email_key(new["email"])
        if app.db.one("SELECT 1 FROM members WHERE email_key = ? AND id != ?",
                      new["email_key"], member_id):
            raise Refused("email_taken", "Another member already has that email address.")
    if "organiser" in data:
        new["organiser"] = int(validate.flag(data["organiser"], "organiser"))
        if not new["organiser"]:
            _keep_an_organiser(app, member)

    new = {column: value for column, value in new.items() if member[column] != value}
    if not new:
        return
    columns = ", ".join(f"{column} = ?" for column in new)    # fixed names from above
    app.db.run(f"UPDATE members SET {columns} WHERE id = ?", *new.values(), member_id)
    if "email_key" in new:
        app.db.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
    if new.get("organiser") == 0:
        app.db.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    if actor["id"] != member_id or actor["organiser"]:
        app.record(actor, "member_changed", member_id=member_id)


def switch_off(app, actor, member_id):
    """Log them out, free their places on future trips, keep their history."""
    member = get(app, member_id)
    if not member["active"]:
        return
    _keep_an_organiser(app, member)
    app.db.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    for table in ("sessions", "login_tokens", "contacts"):
        app.db.run(f"DELETE FROM {table} WHERE member_id = ?", member_id)
    # Nothing still queued for them should go.
    app.db.run("DELETE FROM mail WHERE to_address = ? AND attempts = 0", member["email"])
    app.db.run("UPDATE mail SET gave_up = 1 WHERE to_address = ?", member["email"])
    app.record(actor, "member_switched_off", member_id=member_id)
    bookings.release_all(app, actor, member_id)


def erase(app, actor, member_id):
    """Switch off and wipe their personal details; history shows 'Former member'."""
    member = get(app, member_id)
    if member["erased"]:
        return
    switch_off(app, actor, member_id)
    app.db.run("DELETE FROM login_requests WHERE email_key = ?", member["email_key"])
    app.db.run("DELETE FROM mail WHERE member_id = ? OR to_address = ?", member_id, member["email"])
    app.db.run("UPDATE bookings SET guest_name = 'Guest' WHERE member_id = ?"
               " AND guest_name IS NOT NULL", member_id)
    app.db.run("UPDATE members SET email = '', email_key = NULL, name = ?, phone = '',"
               " organiser = 0, erased = 1 WHERE id = ?", FORMER, member_id)
    app.record(actor, "member_erased", member_id=member_id)
