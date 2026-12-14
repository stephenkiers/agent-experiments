"""Members, logging in, and removing people from the club."""
import hashlib
import secrets
from datetime import timedelta

from . import bookings, messages
from .clock import fmt
from .errors import ApiError
from .fields import boolean, text

LOGIN_LINK_LIFE = timedelta(days=7)
SESSION_LIFE = timedelta(days=90)


def clean_email(value) -> str:
    email = "".join(text(value, "email").split())
    if "@" not in email[1:-1]:
        raise ApiError(400, "That is not an email address.")
    return email


def find_by_email(app, email):
    return app.one("SELECT * FROM members WHERE email_key = ?", email.lower())


def get(app, member_id):
    """An active member, or a 404."""
    member = app.one("SELECT * FROM members WHERE id = ? AND active", member_id)
    if member is None:
        raise ApiError(404, "There is no such member.")
    return member


def public(member) -> dict:
    """A member's details, for organisers and for the member themselves."""
    return {"id": member["id"], "email": member["email"], "name": member["name"],
            "phone": member["phone"], "organiser": bool(member["organiser"])}


def short_name(name: str) -> str:
    """'Mary Jane Oliver' -> 'Mary O.', which is all other members get to see."""
    parts = name.split()
    return parts[0] if len(parts) == 1 else f"{parts[0]} {parts[-1][0].upper()}."


# --- Logging in ------------------------------------------------------------

def _hash(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def _issue(app, kind, member_id, life) -> str:
    secret = secrets.token_urlsafe(32)
    app.run("INSERT INTO tokens VALUES (?, ?, ?, ?)",
            _hash(secret), kind, member_id, fmt(app.clock.now() + life))
    return secret


def _holder(app, kind, secret):
    """The active member holding an unexpired token, or None."""
    return app.one(
        "SELECT m.* FROM tokens t JOIN members m ON m.id = t.member_id "
        "WHERE t.hash = ? AND t.kind = ? AND t.expires > ? AND m.active",
        _hash(secret), kind, fmt(app.clock.now()))


def request_login(app, data):
    member = find_by_email(app, clean_email(data.get("email")))
    # The reply is the same either way, so it does not reveal who is a member.
    if member and member["active"]:
        messages.login(app, member, _issue(app, "login", member["id"], LOGIN_LINK_LIFE))
    return {}


def login(app, data):
    member = _holder(app, "login", text(data.get("token"), "token"))
    if member is None:
        raise ApiError(401, "That login link is not valid or has expired. Ask for a new one.")
    session = _issue(app, "session", member["id"], SESSION_LIFE)
    return {"session": session, "member_id": member["id"], "organiser": bool(member["organiser"])}


def authenticate(app, session: str):
    member = _holder(app, "session", session)
    if member is None:
        raise ApiError(401, "Please log in.")
    return member


# --- Managing members ------------------------------------------------------

def add(app, data):
    email = clean_email(data.get("email"))
    name = text(data.get("name"), "name")
    phone = text(data.get("phone", ""), "phone", required=False)
    organiser = boolean(data.get("organiser", False), "organiser")

    existing = find_by_email(app, email)
    if existing and existing["active"]:
        raise ApiError(409, "There is already a member with that email address.")
    if existing:
        # A returning member gets their old record back, and so their history.
        app.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1 "
                "WHERE id = ?", email, name, phone, organiser, existing["id"])
        return existing["id"]
    return app.run(
        "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?, ?, ?, ?, ?)",
        email, email.lower(), name, phone, organiser).lastrowid


def update(app, actor, member_id, data):
    if not actor["organiser"]:
        if actor["id"] != member_id:
            raise ApiError(403, "You can only change your own details.")
        if set(data) - {"name", "phone"}:
            raise ApiError(403, "You can change your name and phone. Ask an organiser for the rest.")
    member = get(app, member_id)

    if "name" in data:
        app.run("UPDATE members SET name = ? WHERE id = ?", text(data["name"], "name"), member_id)
    if "phone" in data:
        app.run("UPDATE members SET phone = ? WHERE id = ?",
                text(data["phone"], "phone", required=False), member_id)
    if "email" in data:
        email = clean_email(data["email"])
        other = find_by_email(app, email)
        if other and other["id"] != member_id:
            raise ApiError(409, "That email address belongs to another member or a removed one.")
        app.run("UPDATE members SET email = ?, email_key = ? WHERE id = ?",
                email, email.lower(), member_id)
        if email.lower() != member["email_key"]:
            app.run("DELETE FROM tokens WHERE member_id = ? AND kind = 'login'", member_id)
    if "organiser" in data:
        organiser = boolean(data["organiser"], "organiser")
        if member["organiser"] and not organiser:
            _keep_an_organiser(app, member_id)
            _drop_as_contact(app, member_id)
        app.run("UPDATE members SET organiser = ? WHERE id = ?", organiser, member_id)
    return public(get(app, member_id))


def remove(app, member_id):
    """Switch a member off: no login, future places passed on, history kept."""
    member = get(app, member_id)
    if member["organiser"]:
        _keep_an_organiser(app, member_id)
    app.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
    app.run("DELETE FROM tokens WHERE member_id = ?", member_id)
    _drop_as_contact(app, member_id)
    bookings.release_all(app, member_id)


def _keep_an_organiser(app, leaving_id):
    if not app.one("SELECT 1 FROM members WHERE organiser AND active AND id != ?", leaving_id):
        raise ApiError(409, "The club needs at least one organiser. Make someone else one first.")


def _drop_as_contact(app, member_id):
    app.run("DELETE FROM contacts WHERE member_id = ? AND trip_id IN "
            "(SELECT id FROM trips WHERE starts_at > ?)", member_id, fmt(app.clock.now()))


def ensure_first_organiser(app, email: str):
    """Make sure the club has someone who can get in."""
    if app.one("SELECT 1 FROM members WHERE organiser AND active"):
        return
    email = clean_email(email)
    add(app, {"email": email, "name": email.split("@")[0], "organiser": True})
