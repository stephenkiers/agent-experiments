"""Members and organisers. Members are switched off, never deleted."""
import json

from . import bookings
from .errors import Refused, StartupError, invalid, not_found


def email_key(email):
    """Addresses are compared ignoring case and spaces."""
    return "".join(email.split()).lower()


def clean_text(value, field, required=True, limit=200):
    if not isinstance(value, str):
        raise invalid(f"{field} must be text.")
    value = value.strip()
    if required and not value:
        raise invalid(f"{field} must not be blank.")
    if len(value) > limit or not all(c.isprintable() for c in value):
        raise invalid(f"{field} is too long or has characters that are not allowed.")
    return value


def clean_email(value):
    email = "".join(clean_text(value, "email", limit=254).split())
    local, at, domain = email.partition("@")
    if not (local and at and domain) or "@" in domain or any(c in email for c in ",;<>"):
        raise invalid("That is not an email address.")
    return email


def clean_flag(value):
    if not isinstance(value, bool):
        raise invalid("organiser must be true or false.")
    return value


def get(app, member_id):
    row = None
    if type(member_id) is int and 0 < member_id < 2**63:
        row = app.db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    if not row:
        raise not_found("member")
    return row


def find_by_email(app, email):
    return app.db.execute(
        "SELECT * FROM members WHERE email_key = ?", (email_key(email),)).fetchone()


def record(app, actor, action, member=None, trip_id=None):
    """Add to the history organisers read at GET /log."""
    app.db.execute(
        "INSERT INTO log (at, by_email, action, member_email, trip_id) VALUES (?, ?, ?, ?, ?)",
        (app.now_text(), actor["email"] if actor else None, action,
         member["email"] if member else None, trip_id))


def history(app):
    return [{"at": r["at"], "by": r["by_email"], "action": r["action"],
             "member": r["member_email"], "trip_id": r["trip_id"]}
            for r in app.db.execute("SELECT * FROM log ORDER BY id")]


def create_first_organiser(app, email):
    if app.db.execute("SELECT 1 FROM members").fetchone():
        return
    try:
        email = clean_email(email)
    except Refused:
        raise StartupError("Set ORGANISER_EMAIL to the first organiser's email address.")
    app.db.execute(
        "INSERT INTO members (email, email_key, name, organiser) VALUES (?, ?, 'Organiser', 1)",
        (email, email_key(email)))


def club_contact(app):
    if app.config.club_contact:
        return app.config.club_contact
    row = app.db.execute(
        "SELECT email FROM members WHERE organiser = 1 AND active = 1 ORDER BY id").fetchone()
    return row["email"]


def listing(app):
    return [{"id": r["id"], "name": r["name"], "email": r["email"], "phone": r["phone"],
             "organiser": bool(r["organiser"]), "active": bool(r["active"])}
            for r in app.db.execute("SELECT * FROM members ORDER BY id")]


def add(app, actor, body):
    """Add a member, or switch a removed one back on with the new details."""
    email = clean_email(body.get("email"))
    name = clean_text(body.get("name"), "name")
    phone = clean_text(body.get("phone") or "", "phone", required=False, limit=50)
    organiser = clean_flag(body.get("organiser", False))
    existing = find_by_email(app, email)
    if existing and existing["active"]:
        raise Refused(409, "email_taken", "A member already has that email address.")
    values = (email, email_key(email), name, phone, organiser)
    if existing:
        member_id = existing["id"]
        app.db.execute("UPDATE members SET email = ?, email_key = ?, name = ?, phone = ?,"
                       " organiser = ?, active = 1 WHERE id = ?", values + (member_id,))
    else:
        member_id = app.db.execute(
            "INSERT INTO members (email, email_key, name, phone, organiser)"
            " VALUES (?, ?, ?, ?, ?)", values).lastrowid
    record(app, actor, "member_added", get(app, member_id))
    app.mailer.queue("welcome", email, {"name": name}, member_id=member_id)
    return member_id


def require_another_organiser(app, member):
    if member["organiser"] and member["active"] and not app.db.execute(
            "SELECT 1 FROM members WHERE organiser = 1 AND active = 1 AND id != ?",
            (member["id"],)).fetchone():
        raise Refused(409, "last_organiser", "The club must keep at least one organiser.")


def change(app, actor, member_id, body):
    member = get(app, member_id)
    if not member["active"]:
        raise not_found("member")
    new = dict(member)
    if "name" in body:
        new["name"] = clean_text(body["name"], "name")
    if "phone" in body:
        new["phone"] = clean_text(body["phone"] or "", "phone", required=False, limit=50)
    if "organiser" in body:
        new["organiser"] = int(clean_flag(body["organiser"]))
        if not new["organiser"]:
            require_another_organiser(app, member)
    if "email" in body:
        new["email"] = clean_email(body["email"])
        other = find_by_email(app, new["email"])
        if other and other["id"] != member_id:
            raise Refused(409, "email_taken", "A member already has that email address.")
    app.db.execute(
        "UPDATE members SET email = ?, email_key = ?, name = ?, phone = ?, organiser = ?"
        " WHERE id = ?", (new["email"], email_key(new["email"]), new["name"], new["phone"],
                          new["organiser"], member_id))
    if email_key(new["email"]) != member["email_key"]:
        sign_out_completely(app, member_id)  # the old address may be someone else's
        drop_unsent_login_mail(app, member_id)
    if member["organiser"] and not new["organiser"]:
        drop_as_contact(app, member_id)
    record(app, actor, "member_changed", get(app, member_id))


def remove(app, actor, member_id):
    member = get(app, member_id)
    if not member["active"]:
        return
    require_another_organiser(app, member)
    app.db.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
    sign_out_completely(app, member_id)
    drop_as_contact(app, member_id)
    app.db.execute("UPDATE mail SET retrying = 0 WHERE member_id = ?", (member_id,))
    record(app, actor, "member_removed", member)
    bookings.release_all(app, member_id)


def sign_out_completely(app, member_id):
    """End every session and stop every emailed link from working."""
    app.db.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))
    app.db.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))


def drop_unsent_login_mail(app, member_id):
    """A login link still waiting to be sent, or retried, is addressed to the old address."""
    rows = app.db.execute(
        "SELECT id, message FROM mail WHERE member_id = ?", (member_id,)).fetchall()
    for row in rows:
        if json.loads(row["message"])["kind"] == "login":
            app.db.execute("UPDATE mail SET retrying = 0 WHERE id = ?", (row["id"],))


def drop_as_contact(app, member_id):
    app.db.execute(
        "DELETE FROM contacts WHERE member_id = ? AND trip_id IN"
        " (SELECT id FROM trips WHERE starts_at > ?)", (member_id, app.now_text()))
