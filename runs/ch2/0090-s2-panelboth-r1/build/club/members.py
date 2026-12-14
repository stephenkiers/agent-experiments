"""The membership list. Members are switched off, never deleted, so history stays."""
from . import bookings, mail, validate
from .errors import conflict, invalid, not_found

FORMER = "Former member"


def require(tx, member_id):
    member = tx.one("SELECT * FROM members WHERE id = ?", member_id)
    if member is None or member["erased"]:
        raise not_found("There is no such member.")
    return member


def public(member):
    return {"id": member["id"], "name": member["name"], "email": member["email"],
            "phone": member["phone"], "organiser": bool(member["organiser"])}


def listing(tx):
    return [dict(public(m), active=bool(m["active"]))
            for m in tx.all("SELECT * FROM members ORDER BY id")]


def insert(tx, email, name, phone="", organiser=False):
    return tx.run("INSERT INTO members (email, email_key, name, phone, organiser)"
                  " VALUES (?, ?, ?, ?, ?)",
                  email, validate.email_key(email), name, phone, int(organiser)).lastrowid


def add(tx, actor, body):
    """Adding a switched-off member's address brings back their old record."""
    email = validate.email(body.get("email"))
    name = validate.text(body.get("name"), "name")
    phone = validate.text(body.get("phone"), "phone", required=False, limit=50)
    organiser = validate.boolean(body.get("organiser", False), "organiser")
    old = tx.one("SELECT * FROM members WHERE email_key = ?", validate.email_key(email))
    if old is None:
        member_id = insert(tx, email, name, phone, organiser)
    elif old["active"]:
        raise conflict("email_taken", "There is already a member with that email address.")
    else:
        member_id = old["id"]
        tx.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1"
               " WHERE id = ?", email, name, phone, int(organiser), member_id)
    tx.log(actor, "member_added", member_id)
    return member_id


def _keep_an_organiser(tx, member):
    if member["organiser"] and member["active"] and not tx.one(
            "SELECT 1 FROM members WHERE organiser = 1 AND active = 1 AND id <> ?", member["id"]):
        raise conflict("last_organiser", "The club must keep at least one organiser.")


def _update_profile(tx, member, body):
    name = validate.text(body["name"], "name") if "name" in body else member["name"]
    phone = (validate.text(body["phone"], "phone", required=False, limit=50)
             if "phone" in body else member["phone"])
    tx.run("UPDATE members SET name = ?, phone = ? WHERE id = ?", name, phone, member["id"])


def change_own(tx, member, body):
    if set(body) - {"name", "phone"}:
        raise invalid("You can change your name and phone number. Ask an organiser for the rest.")
    _update_profile(tx, member, body)


def change(tx, actor, member_id, body):
    member = require(tx, member_id)
    if set(body) - {"name", "phone", "email", "organiser"}:
        raise invalid("Only name, phone, email and organiser can be changed.")
    _update_profile(tx, member, body)
    if "email" in body:
        _change_email(tx, member, validate.email(body["email"]))
    if "organiser" in body:
        organiser = validate.boolean(body["organiser"], "organiser")
        if not organiser:
            _keep_an_organiser(tx, member)
            tx.run("DELETE FROM contacts WHERE member_id = ?", member_id)
        tx.run("UPDATE members SET organiser = ? WHERE id = ?", int(organiser), member_id)
    tx.log(actor, "member_changed", member_id)


def _change_email(tx, member, email):
    key = validate.email_key(email)
    if tx.one("SELECT 1 FROM members WHERE email_key = ? AND id <> ?", key, member["id"]):
        raise conflict("email_taken", "There is already a member with that email address.")
    if key != member["email_key"]:
        # Links sent to the old address must not still work.
        tx.run("DELETE FROM login_tokens WHERE member_id = ?", member["id"])
        mail.withdraw(tx, ["login"], member_id=member["id"])
    tx.run("UPDATE members SET email = ?, email_key = ? WHERE id = ?", email, key, member["id"])
    tx.run("UPDATE mail SET recipient = ? WHERE member_id = ? AND gave_up = 0",
           email, member["id"])


def switch_off(tx, actor, member_id, action="member_switched_off"):
    """Log them out, free their future places and pass those on. They are not emailed."""
    member = require(tx, member_id)
    _keep_an_organiser(tx, member)
    tx.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    for table in ("sessions", "login_tokens", "contacts"):
        tx.run("DELETE FROM %s WHERE member_id = ?" % table, member_id)
    tx.run("DELETE FROM mail WHERE member_id = ? AND attempts = 0", member_id)
    tx.run("UPDATE mail SET gave_up = 1 WHERE member_id = ?", member_id)
    booked = tx.all("SELECT t.* FROM bookings b JOIN trips t ON t.id = b.trip_id"
                    " WHERE b.member_id = ? AND t.cancelled = 0 AND t.starts_at > ?",
                    member_id, tx.now)
    for trip in booked:
        bookings.drop_out(tx, actor, trip, member_id, tell_them=False)
    tx.log(actor, action, member_id)


def erase(tx, actor, member_id):
    member = require(tx, member_id)
    switch_off(tx, actor, member_id, action="member_erased")
    tx.run("DELETE FROM mail WHERE member_id = ? OR about_id = ?", member_id, member_id)
    tx.run("DELETE FROM login_requests WHERE email_key = ?", member["email_key"])
    tx.run("UPDATE bookings SET guest_name = 'Guest' WHERE member_id = ?"
           " AND guest_name IS NOT NULL", member_id)
    tx.run("UPDATE members SET email = NULL, email_key = NULL, name = ?, phone = '',"
           " organiser = 0, erased = 1 WHERE id = ?", FORMER, member_id)
