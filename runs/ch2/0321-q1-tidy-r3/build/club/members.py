"""Members: adding, removing and looking them up."""

from . import audit, bookings
from .errors import Refused
from .fields import clean_email, email_key, text


def by_email(app, address):
    """The active member with this address, or None."""
    return app.store.one(
        "SELECT * FROM members WHERE email_key = ? AND active", email_key(address)
    )


def get_active(app, member_id):
    row = None
    if type(member_id) is int and 0 < member_id < 2**62:
        row = app.store.one("SELECT * FROM members WHERE id = ? AND active", member_id)
    if row is None:
        raise Refused(404, "There is no member like that in the club.")
    return row


def count_active(app):
    return app.store.one("SELECT COUNT(*) AS n FROM members WHERE active")["n"]


def insert(app, email, name, phone, organiser):
    return app.store.run(
        "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?, ?, ?, ?, ?)",
        email, email_key(email), name, phone, int(organiser),
    )


def clean_phone(value):
    """A phone number as short text; nothing at all gives ""."""
    if not value:
        return ""
    return text(value, "Please give the phone number as short text.", 50)


def add(app, now, actor, body):
    email = clean_email(body.get("email"))
    name = text(body.get("name"), "Please give the name of the new member.")
    phone = clean_phone(body.get("phone"))
    organiser = body.get("organiser", False)
    if not isinstance(organiser, bool):
        raise Refused(400, "Please say yes or no to being an organiser.")

    existing = app.store.one("SELECT * FROM members WHERE email_key = ?", email_key(email))
    if existing and existing["active"]:
        raise Refused(409, "Another member already uses that email address.")
    if existing:  # someone who left has come back: same record, so history holds
        member_id = existing["id"]
        app.store.run(
            "UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1"
            " WHERE id = ?",
            email, name, phone, int(organiser), member_id,
        )
    else:
        member_id = insert(app, email, name, phone, organiser)
    audit.record(app, now, actor, "added member", {"email": email})
    return {"id": member_id}


def change(app, now, actor, member_id, body):
    """Correct a member's name, phone or email. Every value is checked before any is saved."""
    member = get_active(app, member_id)
    if not any(key in body for key in ("name", "phone", "email")):
        raise Refused(400, "Please give a name, phone number or email address to change.")
    changes = {}
    if "name" in body:
        changes["name"] = text(body["name"], "Please give the name of the member.")
    if "phone" in body:
        changes["phone"] = clean_phone(body["phone"])
    if "email" in body:
        email = clean_email(body["email"])
        other = app.store.one(
            "SELECT id FROM members WHERE email_key = ? AND id <> ?", email_key(email), member_id
        )
        if other:
            raise Refused(409, "Another member already uses that email address.")
        changes["email"] = email
        changes["email_key"] = email_key(email)
    names = list(changes)
    app.store.run(
        "UPDATE members SET " + ", ".join(f"{n} = ?" for n in names) + " WHERE id = ?",
        *[changes[n] for n in names], member_id,
    )
    if "email" in changes and changes["email_key"] != member["email_key"]:
        # links already sent to the old address must stop working; sessions stay
        app.store.run("DELETE FROM tokens WHERE member_id = ? AND kind = 'login'", member_id)
    audit.record(app, now, actor, "changed member", member)


def remove(app, now, actor, member_id):
    """Switch a member off and pass on their places on trips still to come."""
    member = app.store.one("SELECT * FROM members WHERE id = ?", member_id)
    if member is None:
        raise Refused(404, "There is no member like that in the club.")
    if not member["active"]:
        return
    if member["organiser"]:
        others = app.store.one(
            "SELECT COUNT(*) AS n FROM members WHERE organiser AND active AND id <> ?", member_id
        )
        if not others["n"]:
            raise Refused(409, "The club needs at least one organiser, so add another first.")
    app.store.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    app.store.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    app.store.run("DELETE FROM tokens WHERE member_id = ?", member_id)
    audit.record(app, now, actor, "removed member", member)
    bookings.release_all(app, now, member_id)
