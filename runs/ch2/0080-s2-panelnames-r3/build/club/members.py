"""Members, and logging in. Functions expect to run inside a database transaction."""
import hashlib
import secrets

from . import bookings
from .errors import Refused, bad_request, conflict, not_found

LOGIN_LINK = "https://club.example/login?token="


def email_key(email):
    """Addresses are compared ignoring case and spaces."""
    return "".join(email.split()).lower()


def clean_email(value):
    if not isinstance(value, str):
        raise bad_request("An email address is needed.", "bad_email")
    email = "".join(value.split())
    local, _, domain = email.partition("@")
    if not local or not domain or "@" in domain or len(email) > 254 or not email.isprintable():
        raise bad_request("That is not an email address.", "bad_email")
    return email


def clean_text(value, what, required=True, limit=200):
    """A one-line piece of text; line breaks and runs of spaces become single spaces."""
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise bad_request(f"The {what} must be text.")
    text = " ".join(value.split())
    if required and not text:
        raise bad_request(f"The {what} cannot be blank.")
    if len(text) > limit:
        raise bad_request(f"The {what} is too long.")
    return text


def clean_flag(value):
    if not isinstance(value, bool):
        raise bad_request("'organiser' must be true or false.")
    return value


def short_name(name):
    """'Mary Owens' -> 'Mary O.'"""
    words = name.split()
    return words[0] if len(words) < 2 else f"{words[0]} {words[-1][0].upper()}."


def get(app, member_id):
    if type(member_id) is not int or not 0 < member_id < 2**62:
        raise bad_request("'member_id' must be a member's number.")
    member = app.db.one("SELECT * FROM members WHERE id = ?", member_id)
    if not member:
        raise not_found("member")
    return member


def club_contact(app):
    """The configured address, else that of the earliest organiser."""
    if app.config.club_contact:
        return app.config.club_contact
    row = app.db.one("SELECT email FROM members ORDER BY (organiser AND active) DESC, id LIMIT 1")
    return row["email"]


def create_first_organiser(app, email):
    if not app.db.one("SELECT 1 FROM members"):
        app.db.run("INSERT INTO members (email, email_key, name, organiser) VALUES (?, ?, 'Organiser', 1)",
                   clean_email(email), email_key(email))


def add(app, actor, data):
    email = clean_email(data.get("email"))
    name = clean_text(data.get("name"), "name")
    phone = clean_text(data.get("phone"), "phone number", required=False, limit=40)
    organiser = clean_flag(data.get("organiser", False))
    old = app.db.one("SELECT * FROM members WHERE email_key = ?", email_key(email))
    if old and old["active"]:
        raise conflict("email_taken", "A member with that email address already exists.")
    if old:  # someone coming back: their old record and history are switched on again
        member_id = old["id"]
        app.db.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
                   email, name, phone, organiser, member_id)
    else:
        member_id = app.db.run(
            "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?, ?, ?, ?, ?)",
            email, email_key(email), name, phone, organiser).lastrowid
    app.record(actor, "member_added", member=email)
    app.mailer.queue("welcome", email, {"name": name}, [club_contact(app)], member_id=member_id)
    return member_id


def _keep_an_organiser(app, member):
    if member["organiser"] and member["active"] and not app.db.one(
            "SELECT 1 FROM members WHERE organiser AND active AND id != ?", member["id"]):
        raise conflict("last_organiser", "The club must have at least one organiser.")


def change(app, actor, member_id, data):
    old = get(app, member_id)
    new = dict(old)
    if "name" in data:
        new["name"] = clean_text(data["name"], "name")
    if "phone" in data:
        new["phone"] = clean_text(data["phone"], "phone number", required=False, limit=40)
    if "email" in data:
        new["email"] = clean_email(data["email"])
        new["email_key"] = email_key(new["email"])
        if app.db.one("SELECT 1 FROM members WHERE email_key = ? AND id != ?", new["email_key"], member_id):
            raise conflict("email_taken", "A member with that email address already exists.")
    if "organiser" in data:
        new["organiser"] = int(clean_flag(data["organiser"]))
        if not new["organiser"]:
            _keep_an_organiser(app, old)
            app.db.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    if new == dict(old):
        return
    app.db.run("UPDATE members SET email = ?, email_key = ?, name = ?, phone = ?, organiser = ? WHERE id = ?",
               new["email"], new["email_key"], new["name"], new["phone"], new["organiser"], member_id)
    if new["email_key"] != old["email_key"]:  # links sent to the old address stop working
        app.db.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
    app.record(actor, "member_changed", member=new["email"])


def switch_off(app, actor, member_id):
    member = get(app, member_id)
    if not member["active"]:
        return
    _keep_an_organiser(app, member)
    app.db.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    app.db.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
    app.db.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    app.db.run("DELETE FROM contacts WHERE member_id = ?", member_id)
    app.record(actor, "member_removed", member=member["email"])
    bookings.release_all(app, actor, member)


# -- logging in --

def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def request_link(app, data):
    """Says nothing about whether the address belongs to a member."""
    key = email_key(clean_email(data.get("email")))
    now = app.clock.now()
    app.db.run("DELETE FROM link_requests WHERE at <= ?", now - 3600)
    recent = app.db.one("SELECT COUNT(*) FROM link_requests WHERE email_key = ?", key)[0]
    if recent >= app.config.login_links_per_hour:
        return
    app.db.run("INSERT INTO link_requests VALUES (?, ?)", key, now)
    member = app.db.one("SELECT * FROM members WHERE email_key = ? AND active", key)
    if member:
        token = secrets.token_urlsafe(32)
        app.db.run("INSERT INTO login_tokens VALUES (?, ?, ?)",
                   _hash(token), member["id"], now + app.config.login_link_days * 86400)
        app.mailer.queue("login", member["email"], {"name": member["name"], "link": LOGIN_LINK + token},
                         [club_contact(app)], member_id=member["id"])


def _member_for(app, table, secret):
    return app.db.one(
        f"SELECT m.* FROM {table} t JOIN members m ON m.id = t.member_id"
        " WHERE t.hash = ? AND t.expires_at > ? AND m.active", _hash(secret), app.clock.now())


def log_in(app, data):
    token = data.get("token")
    member = _member_for(app, "login_tokens", token) if isinstance(token, str) else None
    if not member:
        raise Refused(401, "bad_token", "That login link does not work any more. Please ask for a new one.")
    session = secrets.token_urlsafe(32)
    app.db.run("INSERT INTO sessions VALUES (?, ?, ?)",
               _hash(session), member["id"], app.clock.now() + app.config.session_days * 86400)
    return {"session": session, "member_id": member["id"], "organiser": bool(member["organiser"])}


def for_session(app, session):
    member = _member_for(app, "sessions", session)
    if not member:
        raise Refused(401, "not_logged_in", "Please log in.")
    return member


def log_out(app, session):
    app.db.run("DELETE FROM sessions WHERE hash = ?", _hash(session))


def log_out_everywhere(app, member_id):
    """For a lost phone: its sessions and any login links in its mail stop working."""
    app.db.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    app.db.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)


def listing(app):
    return [{"id": m["id"], "name": m["name"], "email": m["email"], "phone": m["phone"],
             "organiser": bool(m["organiser"]), "active": bool(m["active"])}
            for m in app.db.all("SELECT * FROM members ORDER BY id")]
