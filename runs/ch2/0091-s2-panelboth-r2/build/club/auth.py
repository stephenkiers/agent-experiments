"""Login links and sessions. Only hashes of the secrets are stored."""

import hashlib
import secrets

from . import validate
from .errors import BadInput, NotLoggedIn
from .mail import LOGIN_PAGE

SAME_REPLY = {"message": "If that address belongs to a member, a login link is on its way."}


def _hash(secret):
    return hashlib.sha256(secret.encode()).hexdigest()


def request_link(app, db, address):
    """The reply never shows whether the address is a member's."""
    if not isinstance(address, str) or not address.strip():
        raise BadInput("bad_email", "Please give your email address.")
    key = validate.email_key(address)[:254]
    now = app.now()
    db.execute("DELETE FROM login_requests WHERE at <= ?", (now - 3600,))
    recent = db.execute("SELECT COUNT(*) FROM login_requests WHERE email_key = ?",
                        (key,)).fetchone()[0]
    if recent >= app.config.login_links_per_hour:
        return SAME_REPLY
    db.execute("INSERT INTO login_requests (email_key, at) VALUES (?, ?)", (key, now))

    member = db.execute("SELECT * FROM members WHERE email_key = ? AND active = 1",
                        (key,)).fetchone()
    if member:
        token = secrets.token_urlsafe(32)
        expires = now + app.config.login_link_days * 86400
        db.execute("INSERT INTO login_tokens VALUES (?, ?, ?)",
                   (_hash(token), member["id"], expires))
        app.mailer.queue(db, "login", member["email"],
                         {"name": member["name"], "link": f"{LOGIN_PAGE}?token={token}",
                          "link_days": app.config.login_link_days},
                         about_member_id=member["id"], expires_at=expires)
    return SAME_REPLY


def log_in(app, db, token):
    """A link can be used more than once until it expires."""
    if not isinstance(token, str):
        raise BadInput("bad_token", "Please give the token from your login link.")
    now = app.now()
    member = db.execute(
        "SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id"
        " WHERE t.hash = ? AND t.expires_at > ? AND m.active = 1", (_hash(token), now)).fetchone()
    if not member:
        raise NotLoggedIn("bad_link", "That login link doesn't work any more. Please ask for a new one.")
    session = secrets.token_urlsafe(32)
    db.execute("INSERT INTO sessions VALUES (?, ?, ?)",
               (_hash(session), member["id"], now + app.config.session_days * 86400))
    return {"session": session, "member_id": member["id"], "organiser": bool(member["organiser"])}


def member_for(app, db, authorization):
    """The member behind an 'Authorization: Bearer ...' header."""
    scheme, _, session = (authorization or "").partition(" ")
    member = None
    if scheme.lower() == "bearer" and session.strip():
        member = db.execute(
            "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id"
            " WHERE s.hash = ? AND s.expires_at > ? AND m.active = 1",
            (_hash(session.strip()), app.now())).fetchone()
    if not member:
        raise NotLoggedIn("not_logged_in", "Please log in.")
    return member


def sign_out_everywhere(db, member_id):
    db.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))


def cancel_links(db, member_id):
    db.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))
