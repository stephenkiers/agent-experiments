"""Members, logging in and sessions. Call inside app.transaction()."""
import hashlib
import secrets

from . import trips
from .config import EMAIL_RE
from .core import DAY, HOUR, Refused, bad

LINK = "https://club.example/login?token="
FORMER = "Former member"


def email_key(email):
    """Addresses are compared ignoring case and spaces."""
    return "".join(email.split()).casefold()


def digest(token):
    return hashlib.sha256(token.encode("utf-8", "surrogatepass")).hexdigest()


def clean_email(value):
    email = "".join(value.split()) if isinstance(value, str) else ""
    if len(email) > 254 or not EMAIL_RE.fullmatch(email) or not email.isprintable():
        raise bad("A valid email address is needed.")
    return email


def clean_name(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 100:
        raise bad("A name is needed (up to 100 characters).")
    return " ".join(value.split())


def clean_phone(value):
    if value is None:
        return ""
    if not isinstance(value, str) or len(value) > 50:
        raise bad("phone must be text.")
    return value.strip()


def clean_flag(name, value):
    if not isinstance(value, bool):
        raise bad(f"{name} must be true or false.")
    return value


def by_email(app, email):
    return app.db.execute("SELECT * FROM members WHERE email_key=?", (email_key(email),)).fetchone()


def require_member(app, member_id, active=True):
    member = app.member(member_id) if 0 < member_id < 2 ** 62 else None
    if member is None or (active and not member["active"]):
        raise Refused(404, "not_found", "There is no such member.")
    return member


def create_first_organiser(app, email):
    email = clean_email(email)
    app.db.execute("INSERT INTO members (name, email, email_key, organiser) VALUES (?,?,?,1)",
                   ("Organiser", email, email_key(email)))


# --- logging in ---

def request_link(app, email):
    """Silently does nothing for strangers and over-eager askers, so replies never differ."""
    if not isinstance(email, str):
        raise bad("An email address is needed.")
    key = digest(email_key(email))
    now = app.now()
    app.db.execute("DELETE FROM link_requests WHERE at<=?", (now - HOUR,))
    count = app.db.execute("SELECT COUNT(*) FROM link_requests WHERE email_key=?", (key,)).fetchone()[0]
    if count >= app.config["login_links_per_hour"]:
        return
    app.db.execute("INSERT INTO link_requests VALUES (?,?)", (key, now))
    member = by_email(app, email) if email.isprintable() else None
    if member is not None and member["active"]:
        token = new_token(app, "login", member["id"], app.config["login_link_days"])
        app.mailer.queue("login", member, link=LINK + token)


def new_token(app, kind, member_id, days):
    token = secrets.token_urlsafe(32)
    app.db.execute("DELETE FROM tokens WHERE expires_at<=?", (app.now(),))
    app.db.execute("INSERT INTO tokens VALUES (?,?,?,?)",
                   (digest(token), kind, member_id, app.now() + days * DAY))
    return token


def token_owner(app, kind, token):
    return app.db.execute(
        "SELECT m.* FROM tokens t JOIN members m ON m.id=t.member_id "
        "WHERE t.hash=? AND t.kind=? AND t.expires_at>? AND m.active=1",
        (digest(token), kind, app.now())).fetchone()


def log_in(app, token):
    member = token_owner(app, "login", token) if isinstance(token, str) else None
    if member is None:
        raise Refused(401, "not_logged_in", "That login link doesn't work. Please ask for a new one.")
    session = new_token(app, "session", member["id"], app.config["session_days"])
    return {"session": session, "member_id": member["id"], "organiser": bool(member["organiser"])}


def log_out(app, token):
    app.db.execute("DELETE FROM tokens WHERE hash=? AND kind='session'", (digest(token),))


def log_out_everywhere(app, member_id):
    app.db.execute("DELETE FROM tokens WHERE member_id=? AND kind='session'", (member_id,))


# --- managing members ---

def public(member):
    return {"id": member["id"], "name": member["name"], "email": member["email"] or "",
            "phone": member["phone"], "organiser": bool(member["organiser"]),
            "active": bool(member["active"]), "hidden": bool(member["hidden"])}


def list_members(app):
    return [public(m) for m in app.db.execute("SELECT * FROM members ORDER BY id").fetchall()]


def add(app, actor, body):
    """Adding a removed member's address again switches their old record back on."""
    email = clean_email(body.get("email"))
    name = clean_name(body.get("name"))
    phone = clean_phone(body.get("phone"))
    organiser = clean_flag("organiser", body.get("organiser", False))
    existing = by_email(app, email)
    if existing is not None and existing["active"]:
        raise Refused(409, "duplicate_email", "A member with that email address already exists.")
    values = (name, email, email_key(email), phone, organiser)
    if existing is None:
        member_id = app.db.execute(
            "INSERT INTO members (name, email, email_key, phone, organiser) VALUES (?,?,?,?,?)",
            values).lastrowid
    else:
        member_id = existing["id"]
        app.db.execute("UPDATE members SET name=?, email=?, email_key=?, phone=?, organiser=?, "
                       "active=1 WHERE id=?", values + (member_id,))
    app.record("member_added", actor["id"], member_id)
    app.mailer.queue("welcome", app.member(member_id))
    return {"id": member_id}


def keep_an_organiser(app, member):
    others = app.db.execute("SELECT COUNT(*) FROM members WHERE organiser=1 AND active=1 AND id<>?",
                            (member["id"],)).fetchone()[0]
    if member["organiser"] and member["active"] and not others:
        raise Refused(409, "last_organiser",
                      "The club must have at least one organiser. Make someone else an organiser first.")


def change(app, actor, member_id, body):
    if not actor["organiser"]:
        if member_id != actor["id"] or set(body) & {"email", "organiser", "hidden"}:
            raise Refused(403, "not_allowed", "You can change only your own name and phone number.")
    member = require_member(app, member_id)
    fields = {}
    if "name" in body:
        fields["name"] = clean_name(body["name"])
    if "phone" in body:
        fields["phone"] = clean_phone(body["phone"])
    if "hidden" in body:
        fields["hidden"] = clean_flag("hidden", body["hidden"])
    if "organiser" in body:
        fields["organiser"] = clean_flag("organiser", body["organiser"])
        if not fields["organiser"]:
            keep_an_organiser(app, member)
            app.db.execute("DELETE FROM contacts WHERE member_id=?", (member_id,))
    if "email" in body:
        email = clean_email(body["email"])
        other = by_email(app, email)
        if other is not None and other["id"] != member_id:
            raise Refused(409, "duplicate_email", "Another member record already has that email address.")
        fields.update(email=email, email_key=email_key(email))
        if fields["email_key"] != member["email_key"]:
            # Links sent to the old address must stop working.
            app.db.execute("DELETE FROM tokens WHERE member_id=? AND kind='login'", (member_id,))
            app.db.execute("DELETE FROM mail WHERE member_id=? AND kind='login'", (member_id,))
        app.mailer.readdress(member_id, email)
    for column, value in fields.items():  # column names are fixed above
        app.db.execute(f"UPDATE members SET {column}=? WHERE id=?", (value, member_id))
    if fields:
        app.record("member_changed", actor["id"], member_id)


def remove(app, actor, member_id):
    """Switch a member off. Their history stays; future places pass to people waiting."""
    member = require_member(app, member_id, active=False)
    if not member["active"]:
        return
    keep_an_organiser(app, member)
    app.db.execute("UPDATE members SET active=0 WHERE id=?", (member_id,))
    app.db.execute("DELETE FROM tokens WHERE member_id=?", (member_id,))
    app.db.execute("DELETE FROM contacts WHERE member_id=?", (member_id,))
    # Forget reminders that never left, so one is sent if they come back and sign up again.
    app.db.execute("DELETE FROM reminders WHERE member_id=? AND trip_id IN "
                   "(SELECT trip_id FROM mail WHERE member_id=? AND kind='reminder')",
                   (member_id, member_id))
    app.db.execute("DELETE FROM mail WHERE member_id=?", (member_id,))
    app.record("member_removed", actor["id"], member_id)
    trips.drop_from_cancelled(app, member, actor)
    for trip_id in trips.upcoming_ids(app):
        booking = trips.booking_of(app, trip_id, member_id)
        if booking is not None:
            trips.remove_booking(app, app.trip(trip_id), booking, member, actor)
            trips.refresh(app, trip_id)


def erase(app, actor, member_id):
    """Remove a member and wipe their personal details, keeping an anonymous history."""
    remove(app, actor, member_id)
    member = require_member(app, member_id, active=False)
    if member["erased"]:
        return
    if member["email"]:
        app.db.execute("DELETE FROM link_requests WHERE email_key=?", (digest(member["email_key"]),))
    app.db.execute("UPDATE members SET name=?, email=NULL, email_key=NULL, phone='', erased=1 "
                   "WHERE id=?", (FORMER, member_id))
    app.db.execute("UPDATE bookings SET guest_name='Guest' WHERE member_id=? AND guest_name IS NOT NULL",
                   (member_id,))
    app.record("member_erased", actor["id"], member_id)
