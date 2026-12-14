"""Who is in the club. Members are switched off, never deleted, so trip history stays."""
from . import audit, validate
from .errors import Refused


def clean_email(value):
    """The address without any spaces, or '' if it is not one address."""
    if not isinstance(value, str):
        return ""
    email = "".join(value.split())
    local, at, domain = email.partition("@")
    if (not (local and at and domain) or "@" in domain or len(email) > 254
            or not email.isprintable() or any(c in email for c in ',;<>()[]"\\:')):
        return ""
    return email


def email_key(email):
    """Addresses are compared ignoring case and spaces."""
    return "".join(email.split()).casefold()


def _required_email(value):
    email = clean_email(value)
    if not email:
        raise Refused("A valid email address is needed")
    return email


def get(app, member_id):
    row = app.db.one("SELECT * FROM members WHERE id = ?", member_id)
    if row is None:
        raise Refused("There is no such member", 404)
    return row


def get_active(app, member_id):
    member = get(app, member_id)
    if not member["active"]:
        raise Refused("That person is no longer a member", 404)
    return member


def find_by_email(app, email):
    return app.db.one("SELECT * FROM members WHERE email_key = ?", email_key(email))


def ensure_first_organiser(app, address):
    """On the very first start only, so that later changes to this person stick."""
    with app.db.transaction():
        if app.db.one("SELECT 1 FROM members LIMIT 1"):
            return
        email = clean_email(address)
        if not email:
            raise SystemExit("ORGANISER_EMAIL must be set to an email address on first start")
        app.db.run("INSERT INTO members (email, email_key, name, organiser) VALUES (?, ?, ?, 1)",
                   email, email_key(email), "Organiser")


def add(app, actor, body):
    email = _required_email(body.get("email"))
    name = validate.text(body.get("name"), "name")
    phone = validate.text(body.get("phone"), "phone", 40, required=False)
    organiser = validate.flag(body.get("organiser", False), "organiser")
    existing = find_by_email(app, email)
    if existing and existing["active"]:
        raise Refused("There is already a member with that email address", 409)
    if existing:
        member_id = existing["id"]
        app.db.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1"
                   " WHERE id = ?", email, name, phone, organiser, member_id)
    else:
        member_id = app.db.run(
            "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?, ?, ?, ?, ?)",
            email, email_key(email), name, phone, organiser).lastrowid
    audit.record(app, actor, "member_restored" if existing else "member_added",
                 member_id=member_id, detail="as organiser" if organiser else "")
    return member_id


def _keep_an_organiser(app, member):
    if member["organiser"] and member["active"] and not app.db.one(
            "SELECT 1 FROM members WHERE organiser = 1 AND active = 1 AND id != ?", member["id"]):
        raise Refused("The club must have at least one organiser", 409)


def update(app, actor, member_id, body):
    validate.only(body, "email", "name", "phone", "organiser")
    member = get_active(app, member_id)
    changes = {}
    if "name" in body:
        changes["name"] = validate.text(body["name"], "name")
    if "phone" in body:
        changes["phone"] = validate.text(body["phone"], "phone", 40, required=False)
    if "organiser" in body:
        changes["organiser"] = int(validate.flag(body["organiser"], "organiser"))
    if "email" in body:
        changes["email"] = _required_email(body["email"])
        changes["email_key"] = email_key(changes["email"])
        other = find_by_email(app, changes["email"])
        if other and other["id"] != member_id:
            raise Refused("Another member record already has that email address", 409)
    changes = {k: v for k, v in changes.items() if member[k] != v}
    if not changes:
        return
    if changes.get("organiser") == 0:
        _keep_an_organiser(app, member)
        app.db.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    if "email_key" in changes:  # links sent to the old address stop working
        app.db.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
    for column, value in changes.items():  # column names come from the code above
        app.db.run(f"UPDATE members SET {column} = ? WHERE id = ?", value, member_id)
    audit.record(app, actor, "member_changed", member_id=member_id,
                 detail="; ".join(f"{k}: {member[k]!r} -> {v!r}"
                                  for k, v in changes.items() if k != "email_key"))


def remove(app, actor, member_id):
    member = get(app, member_id)
    if not member["active"]:
        return
    _keep_an_organiser(app, member)
    app.db.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    for table in ("sessions", "login_tokens", "contacts", "mail"):
        clause = " AND gave_up = 0" if table == "mail" else ""
        app.db.run(f"DELETE FROM {table} WHERE member_id = ?{clause}", member_id)
    audit.record(app, actor, "member_removed", member_id=member_id)
    app.bookings.release_all(actor, member_id)


def listing(app, include_removed=False):
    rows = app.db.all("SELECT * FROM members WHERE active = 1 OR ? ORDER BY name COLLATE NOCASE, id",
                      include_removed)
    return [{"id": r["id"], "name": r["name"], "email": r["email"], "phone": r["phone"],
             "organiser": bool(r["organiser"]), "active": bool(r["active"])} for r in rows]
