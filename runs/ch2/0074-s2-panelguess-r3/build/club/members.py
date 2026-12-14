"""Members, login links and sessions."""

import hashlib
import secrets

from . import bookings
from .core import ApiError, clean_text

LOGIN_URL = "https://club.example/login?token="
HOUR, DAY = 3600, 86400


def email_key(email):
    return "".join(email.split()).lower()


def clean_email(value):
    if not isinstance(value, str):
        raise ApiError(400, "email must be text")
    email = "".join(value.split())
    local, at, domain = email.partition("@")
    if (not (local and at and domain) or "@" in domain or len(email) > 254
            or not email.isprintable() or any(c in email for c in ",;<>")):
        raise ApiError(400, "that does not look like an email address")
    return email


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def get(app, member_id, active_only=True):
    member = None
    if type(member_id) is int and 0 < member_id < 2**62:
        member = app.one("SELECT * FROM members WHERE id = ?", member_id)
    if member is None or (active_only and not member["active"]):
        raise ApiError(404, "no such member")
    return member


def public(member):
    return {"id": member["id"], "email": member["email"], "name": member["name"],
            "phone": member["phone"], "organiser": bool(member["organiser"]),
            "active": bool(member["active"])}


def bootstrap(app, organiser_email):
    """Create the first organiser, on the very first start only."""
    if app.one("SELECT 1 FROM members LIMIT 1"):
        return
    email = clean_email(organiser_email)
    app.run("INSERT INTO members (email, email_key, name, organiser) VALUES (?, ?, ?, 1)",
            email, email_key(email), email)


# --- logging in ---

def request_login(app, email):
    """Silently does nothing for strangers and floods, so replies never differ."""
    if not isinstance(email, str):
        raise ApiError(400, "email is needed")
    key, now = email_key(email), app.clock.now()
    if len(key) > 254 or not key.isprintable():
        return
    app.run("DELETE FROM login_requests WHERE at <= ?", now - HOUR)
    app.run("DELETE FROM login_tokens WHERE expires <= ?", now)
    app.run("DELETE FROM sessions WHERE expires <= ?", now)
    asked = app.one("SELECT COUNT(*) AS n FROM login_requests WHERE email_key = ?", key)["n"]
    if asked >= app.settings["login_links_per_hour"]:
        return
    app.run("INSERT INTO login_requests (email_key, at) VALUES (?, ?)", key, now)
    member = app.one("SELECT * FROM members WHERE email_key = ? AND active = 1", key)
    if member is None:
        return
    token = secrets.token_urlsafe(32)
    days = app.settings["login_link_days"]
    app.run("INSERT INTO login_tokens VALUES (?, ?, ?)",
            _hash(token), member["id"], now + days * DAY)
    app.mailer.queue("login", {"link": LOGIN_URL + token, "days": days}, member=member,
                     expires_at=now + days * DAY, token_hash=_hash(token))


def login(app, token):
    now = app.clock.now()
    row = None
    if isinstance(token, str):
        row = app.one(
            "SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id"
            " WHERE t.hash = ? AND t.expires > ? AND m.active = 1", _hash(token), now)
    if row is None:
        raise ApiError(401, "that login link is not valid or has expired; ask for a new one")
    session = secrets.token_urlsafe(32)
    app.run("INSERT INTO sessions VALUES (?, ?, ?)",
            _hash(session), row["id"], now + app.settings["session_days"] * DAY)
    return {"session": session, "member_id": row["id"], "organiser": bool(row["organiser"])}


def authenticate(app, session):
    member = app.one(
        "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id"
        " WHERE s.hash = ? AND s.expires > ? AND m.active = 1",
        _hash(session), app.clock.now())
    if member is None:
        raise ApiError(401, "please log in")
    return member


def logout(app, session):
    app.run("DELETE FROM sessions WHERE hash = ?", _hash(session))


def logout_everywhere(app, member):
    app.run("DELETE FROM sessions WHERE member_id = ?", member["id"])
    app.run("DELETE FROM login_tokens WHERE member_id = ?", member["id"])


# --- managing members (organisers) ---

def _flag(value):
    if type(value) is not bool:
        raise ApiError(400, "organiser must be true or false")
    return value


def add(app, actor, data):
    email = clean_email(data.get("email"))
    name = clean_text(data.get("name"), "name", 100)
    phone = data.get("phone")
    phone = None if phone is None else clean_text(phone, "phone", 40, required=False)
    organiser = _flag(data.get("organiser", False))
    existing = app.one("SELECT * FROM members WHERE email_key = ?", email_key(email))
    if existing is not None and existing["active"]:
        raise ApiError(409, "a member with that email address already exists")
    if existing is not None:  # a former member: switch the old record back on
        member_id = existing["id"]
        app.run("UPDATE members SET active = 1, email = ?, name = ?, phone = ?, organiser = ?"
                " WHERE id = ?", email, name,
                existing["phone"] if phone is None else phone, organiser, member_id)
        app.record("member_restored", actor, member_id=member_id, organiser=organiser)
    else:
        member_id = app.run(
            "INSERT INTO members (email, email_key, name, phone, organiser)"
            " VALUES (?, ?, ?, ?, ?)",
            email, email_key(email), name, phone or "", organiser).lastrowid
        app.record("member_added", actor, member_id=member_id, organiser=organiser)
    return member_id


def _keep_an_organiser(app, member):
    if member["organiser"] and not app.one(
            "SELECT 1 FROM members WHERE organiser = 1 AND active = 1 AND id != ?", member["id"]):
        raise ApiError(409, "the club must keep at least one organiser")


def update(app, actor, member_id, data):
    member = get(app, member_id)
    unknown = set(data) - {"name", "email", "phone", "organiser"}
    if unknown:
        raise ApiError(400, f"cannot change: {', '.join(sorted(unknown))}")
    changes = {}
    if "name" in data:
        changes["name"] = clean_text(data["name"], "name", 100)
    if "phone" in data:
        changes["phone"] = clean_text(data["phone"] or "", "phone", 40, required=False)
    if "organiser" in data:
        changes["organiser"] = int(_flag(data["organiser"]))
    if "email" in data:
        changes["email"] = clean_email(data["email"])
        changes["email_key"] = email_key(changes["email"])
        if app.one("SELECT 1 FROM members WHERE email_key = ? AND id != ?",
                   changes["email_key"], member["id"]):
            raise ApiError(409, "that email address belongs to another or former member")
    changes = {k: v for k, v in changes.items() if v != member[k]}
    if not changes:
        return
    if changes.get("organiser") == 0:
        _keep_an_organiser(app, member)
        app.run("DELETE FROM contacts WHERE member_id = ?", member["id"])
    if "email_key" in changes:  # links sent to the old address stop working
        app.run("DELETE FROM login_tokens WHERE member_id = ?", member["id"])
    for column, value in changes.items():
        app.run(f"UPDATE members SET {column} = ? WHERE id = ?", value, member["id"])
    app.record("member_changed", actor, member_id=member["id"], changes={
        k: {"from": member[k], "to": v} for k, v in changes.items() if k != "email_key"})


def remove(app, actor, member_id):
    """Switch a member off. Their history stays; their future places are freed."""
    member = get(app, member_id, active_only=False)
    if not member["active"]:
        return
    _keep_an_organiser(app, member)
    app.run("UPDATE members SET active = 0 WHERE id = ?", member["id"])
    logout_everywhere(app, member)
    app.run("DELETE FROM contacts WHERE member_id = ?", member["id"])
    app.record("member_removed", actor, member_id=member["id"])
    bookings.release_all(app, actor, member)
