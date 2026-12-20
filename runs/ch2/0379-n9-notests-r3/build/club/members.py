"""The membership list."""

from . import auth, bookings, fields, notices
from .fields import Refused
from .settings import StartupError


def ensure_first_organiser(app, address):
    """On the very first start, create the organiser named in ORGANISER_EMAIL."""
    with app.db.transaction():
        if app.db.one("SELECT 1 FROM members"):
            return
        try:
            address = fields.email(address)
        except Refused:
            raise StartupError("Set ORGANISER_EMAIL to the first organiser's email address.")
        app.db.run(
            "INSERT INTO members (email, email_key, name, phone, organiser)"
            " VALUES (?, ?, ?, '', 1)",
            address, fields.email_key(address), address.split("@")[0])


def find(app, member_id):
    member = None
    if type(member_id) is int and 0 < member_id < 2**62:
        member = app.db.one("SELECT * FROM members WHERE id = ?", member_id)
    if member is None:
        raise Refused(404, "no_such_member", "There is no member with that number.")
    return member


def listing(app):
    return [{"id": m["id"], "name": m["name"], "email": m["email"], "phone": m["phone"],
             "organiser": bool(m["organiser"]), "active": bool(m["active"])}
            for m in app.db.all("SELECT * FROM members ORDER BY id")]


def _check_address_free(app, address, member_id=None):
    other = app.db.one("SELECT id FROM members WHERE email_key = ?", fields.email_key(address))
    if other and other["id"] != member_id:
        raise Refused(409, "email_taken", "Another member already has that email address.")


def add(app, organiser, body):
    """Add a member, or switch a former member's record back on with these details."""
    address = fields.email(body.get("email"))
    name = fields.text(body.get("name"), "a name")
    phone = fields.text(body.get("phone"), "a phone number", required=False, limit=40)
    is_organiser = fields.flag(body.get("organiser", False), "organiser")
    key = fields.email_key(address)
    former = app.db.one("SELECT * FROM members WHERE email_key = ? AND NOT active", key)
    if former:
        member_id = former["id"]
        app.db.run(
            "UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1"
            " WHERE id = ?", address, name, phone, is_organiser, member_id)
    else:
        _check_address_free(app, address)
        member_id = app.db.run(
            "INSERT INTO members (email, email_key, name, phone, organiser)"
            " VALUES (?, ?, ?, ?, ?)", address, key, name, phone, is_organiser).lastrowid
    member = find(app, member_id)
    notices.record(app, "member_added", organiser, member)
    notices.tell_member(app, "welcome", member)
    return member_id


def _keep_an_organiser(app, member):
    others = app.db.one(
        "SELECT 1 FROM members WHERE organiser AND active AND id != ?", member["id"])
    if member["organiser"] and member["active"] and not others:
        raise Refused(409, "last_organiser", "The club must have at least one organiser.")


def change(app, organiser, member_id, body):
    member = find(app, member_id)
    if not member["active"]:
        raise Refused(404, "no_such_member", "There is no member with that number.")
    new = dict(member)
    if "email" in body:
        new["email"] = fields.email(body["email"])
        _check_address_free(app, new["email"], member_id)
    if "name" in body:
        new["name"] = fields.text(body["name"], "a name")
    if "phone" in body:
        new["phone"] = fields.text(body["phone"], "a phone number", required=False, limit=40)
    if "organiser" in body:
        new["organiser"] = int(fields.flag(body["organiser"], "organiser"))
    if new == dict(member):
        return
    if not new["organiser"]:
        _keep_an_organiser(app, member)
        app.db.run("DELETE FROM trip_contacts WHERE member_id = ?", member_id)
    if fields.email_key(new["email"]) != member["email_key"]:
        app.db.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
        app.mail.abandon("recipient = ? AND kind = 'login'", member["email"])
    if new["email"] != member["email"]:
        # Mail still on its way follows the member to the corrected address.
        app.db.run("UPDATE mail SET recipient = ? WHERE recipient = ? AND retrying = 1",
                   new["email"], member["email"])
    app.db.run(
        "UPDATE members SET email = ?, email_key = ?, name = ?, phone = ?, organiser = ?"
        " WHERE id = ?", new["email"], fields.email_key(new["email"]), new["name"],
        new["phone"], new["organiser"], member_id)
    notices.record(app, "member_changed", organiser, find(app, member_id))


def remove(app, organiser, member_id):
    """Switch a member off and pass on their places. History is kept and they get no email."""
    member = find(app, member_id)
    if not member["active"]:
        return
    _keep_an_organiser(app, member)
    app.db.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    auth.log_out_everywhere(app, member_id)
    app.db.run("DELETE FROM trip_contacts WHERE member_id = ?", member_id)
    app.mail.abandon("recipient = ?", member["email"])
    notices.record(app, "member_removed", organiser, member)
    bookings.release_all(app, member)
