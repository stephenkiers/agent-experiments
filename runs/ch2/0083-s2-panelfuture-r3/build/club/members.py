"""Members: adding, changing, removing and erasing them."""
import re

from . import auditlog, bookings, mailer
from .errors import Refused

ERASED_NAME = "Former member"


def normalise_email(value):
    """Spaces are dropped; `key()` also ignores case."""
    address = "".join(value.split()) if isinstance(value, str) else ""
    if not re.fullmatch(r"[^@]+@[^@]+", address) or len(address) > 254:
        raise Refused("That is not an email address.", 400)
    return address


def key(address):
    return "".join(address.split()).casefold()


def clean_text(value, label, required=True, limit=100):
    if not isinstance(value, str):
        raise Refused(f"{label} must be text.", 400)
    value = " ".join(value.split())
    if required and not value:
        raise Refused(f"{label} is needed.", 400)
    if len(value) > limit:
        raise Refused(f"{label} is too long.", 400)
    return value


def flag(value):
    if not isinstance(value, bool):
        raise Refused("organiser must be true or false.", 400)
    return int(value)


def get(app, member_id):
    row = None
    if type(member_id) is int and 0 < member_id < 2 ** 62:
        row = app.db.one("SELECT * FROM members WHERE id = ?", member_id)
    if row is None:
        raise Refused("There is no such member.", 404)
    return row


def view(row):
    return {"id": row["id"], "name": row["name"], "email": row["email"], "phone": row["phone"],
            "organiser": bool(row["organiser"]), "active": bool(row["active"]),
            "erased": bool(row["erased"])}


def add(app, actor, data):
    email = normalise_email(data.get("email"))
    fields = dict(email=email, name=clean_text(data.get("name"), "name"),
                  phone=clean_text(data.get("phone", ""), "phone", required=False),
                  organiser=flag(data.get("organiser", False)), active=1)
    existing = app.db.one("SELECT * FROM members WHERE email_key = ?", key(email))
    if existing and existing["active"]:
        raise Refused("There is already a member with that email address.")
    if existing:  # a returning member gets their old record, and history, back
        member_id = existing["id"]
        app.db.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, "
                   "active = ? WHERE id = ?", *fields.values(), member_id)
    else:
        member_id = app.db.insert("members", email_key=key(email), **fields)
    auditlog.record(app, actor, "member_added", member_id=member_id,
                    organiser=bool(fields["organiser"]), returning=bool(existing))
    mailer.queue(app, "welcome", email, {"name": fields["name"]},
                 reply_to=[app.config.contact], member_id=member_id)
    return member_id


def _keep_an_organiser(app, member):
    others = app.db.one("SELECT COUNT(*) AS n FROM members WHERE organiser = 1 AND active = 1 "
                        "AND id != ?", member["id"])["n"]
    if member["organiser"] and member["active"] and not others:
        raise Refused("The club must have at least one organiser. Make someone else an "
                      "organiser first.")


def update(app, actor, member_id, data):
    member = get(app, member_id)
    if member["erased"]:
        raise Refused("That member's details have been erased.")
    unknown = set(data) - {"name", "phone", "email", "organiser"}
    if unknown:
        raise Refused(f"Unknown fields: {', '.join(sorted(unknown))}", 400)
    changes = {}
    if "name" in data:
        changes["name"] = clean_text(data["name"], "name")
    if "phone" in data:
        changes["phone"] = clean_text(data["phone"], "phone", required=False)
    if "organiser" in data:
        changes["organiser"] = flag(data["organiser"])
        if not changes["organiser"]:
            _keep_an_organiser(app, member)
    if "email" in data:
        changes["email"] = normalise_email(data["email"])
        changes["email_key"] = key(changes["email"])
        if app.db.one("SELECT 1 FROM members WHERE email_key = ? AND id != ?",
                      changes["email_key"], member["id"]):
            raise Refused("Another member, possibly a removed one, has that email address.")
    changes = {name: value for name, value in changes.items() if value != member[name]}
    if not changes:
        return
    assignments = ", ".join(f"{name} = ?" for name in changes)
    app.db.run(f"UPDATE members SET {assignments} WHERE id = ?", *changes.values(), member["id"])
    if "email_key" in changes:  # links sent to the old address stop working
        app.db.run("DELETE FROM login_tokens WHERE member_id = ?", member["id"])
    if changes.get("organiser") == 0:
        app.db.run("DELETE FROM trip_contacts WHERE member_id = ?", member["id"])
    details = {"changed": sorted(set(changes) - {"email_key"})}
    if "organiser" in changes:
        details["organiser"] = bool(changes["organiser"])
    auditlog.record(app, actor, "member_changed", member_id=member["id"], **details)


def sign_out_everywhere(app, member_id):
    app.db.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    app.db.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)


def remove(app, actor, member_id):
    """Switch a member off. Their record and past trips stay."""
    member = get(app, member_id)
    if not member["active"]:
        return
    _keep_an_organiser(app, member)
    app.db.run("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", member["id"])
    app.db.run("DELETE FROM trip_contacts WHERE member_id = ?", member["id"])
    sign_out_everywhere(app, member["id"])
    auditlog.record(app, actor, "member_removed", member_id=member["id"])
    bookings.release_all(app, member["id"])
    app.db.run("DELETE FROM mail WHERE member_id = ?", member["id"])


def erase(app, actor, member_id):
    """Remove a former member's personal details, keeping anonymous history."""
    member = get(app, member_id)
    if member["active"]:
        raise Refused("Remove this member first, then erase their details.")
    if member["erased"]:
        return
    app.db.run("DELETE FROM mail WHERE member_id = ? OR about_id = ?", member["id"], member["id"])
    app.db.run("DELETE FROM login_requests WHERE address = ?", member["email_key"])
    app.db.run("UPDATE members SET name = ?, phone = '', email = NULL, email_key = NULL, "
               "erased = 1 WHERE id = ?", ERASED_NAME, member["id"])
    bookings.anonymise_guests(app, member["id"])
    auditlog.record(app, actor, "member_erased", member_id=member["id"])
