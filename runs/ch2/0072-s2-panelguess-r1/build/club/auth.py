"""Login by emailed link. Only hashes of links and sessions are stored."""
import hashlib
import secrets

from . import members
from .errors import Refused

HOUR, DAY = 3600, 86400


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def request_link(app, address):
    """Says nothing about whether the address belongs to anyone."""
    email = members.clean_email(address)
    if not email:
        raise Refused("A valid email address is needed")
    key, now = members.email_key(email), app.clock.now()
    app.db.run("DELETE FROM login_requests WHERE at <= ?", now - HOUR)
    app.db.run("DELETE FROM login_tokens WHERE expires_at <= ?", now)
    app.db.run("DELETE FROM sessions WHERE expires_at <= ?", now)
    asked = app.db.one("SELECT COUNT(*) FROM login_requests WHERE email_key = ?", key)[0]
    if asked >= app.config["login_links_per_hour"]:
        return
    app.db.run("INSERT INTO login_requests VALUES (?, ?)", key, now)
    member = members.find_by_email(app, email)
    if member is None or not member["active"]:
        return
    token = secrets.token_urlsafe(32)
    days = app.config["login_link_days"]
    app.db.run("INSERT INTO login_tokens VALUES (?, ?, ?)", _hash(token), member["id"],
               now + days * DAY)
    app.mail.send("login", member, {
        "link": f"{app.config['site_url']}/login?token={token}", "days": days})


def log_in(app, token):
    row = isinstance(token, str) and app.db.one(
        "SELECT members.* FROM login_tokens JOIN members ON members.id = member_id"
        " WHERE hash = ? AND expires_at > ? AND active = 1", _hash(token), app.clock.now())
    if not row:
        raise Refused("That login link is not valid or has expired. Please ask for a new one.", 401)
    session = secrets.token_urlsafe(32)
    app.db.run("INSERT INTO sessions VALUES (?, ?, ?)", _hash(session), row["id"],
               app.clock.now() + app.config["session_days"] * DAY)
    return {"session": session, "member_id": row["id"], "organiser": bool(row["organiser"])}


def member_for(app, authorization):
    scheme, _, session = (authorization or "").partition(" ")
    row = scheme.lower() == "bearer" and app.db.one(
        "SELECT members.* FROM sessions JOIN members ON members.id = member_id"
        " WHERE hash = ? AND expires_at > ? AND active = 1",
        _hash(session.strip()), app.clock.now())
    if not row:
        raise Refused("Please log in", 401)
    return row


def log_out(app, authorization):
    app.db.run("DELETE FROM sessions WHERE hash = ?", _hash(authorization.partition(" ")[2].strip()))


def log_out_everywhere(app, member_id):
    """For a lost phone: also kills unused login links sitting in its inbox."""
    app.db.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    app.db.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
