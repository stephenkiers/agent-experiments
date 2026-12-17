"""Login links and sessions. Only hashes of tokens are stored."""

import hashlib
import secrets

from . import mail, validate
from .errors import Refused

LINK_LIFETIME = 60 * 60
SESSION_IDLE_LIFETIME = 180 * 24 * 60 * 60
LOGIN_URL = "https://club.example/login?token="


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "surrogatepass")).hexdigest()


def request_link(store, body):
    address = validate.email(body)
    with store.transaction() as (db, now):
        member = db.execute(
            "SELECT id, email FROM members WHERE email = ? AND removed = 0", (address,)
        ).fetchone()
        # Say nothing either way, so strangers cannot find out who is a member.
        if member:
            token = secrets.token_urlsafe(32)
            db.execute("DELETE FROM login_tokens WHERE expires_at <= ?", (now,))
            db.execute(
                "INSERT INTO login_tokens VALUES (?, ?, ?)",
                (_hash(token), member["id"], now + LINK_LIFETIME),
            )
            mail.queue(
                db,
                member["email"],
                "Your login link",
                f"Use this link to log in. It works once, within the next hour:\n\n"
                f"{LOGIN_URL}{token}\n\n"
                f"If you did not ask for it, you can ignore this email.",
                "login",
            )
    return {}


def log_in(store, body):
    token = body.get("token")
    if not isinstance(token, str):
        raise Refused(400, "'token' must be a string")
    with store.transaction() as (db, now):
        member = db.execute(
            "SELECT m.id, m.organiser FROM login_tokens t "
            "JOIN members m ON m.id = t.member_id "
            "WHERE t.hash = ? AND t.expires_at > ?",
            (_hash(token), now),
        ).fetchone()
        if not member:
            raise Refused(401, "that login link is not valid or has expired")
        db.execute("DELETE FROM login_tokens WHERE hash = ?", (_hash(token),))
        session = secrets.token_urlsafe(32)
        db.execute(
            "INSERT INTO sessions VALUES (?, ?, ?)", (_hash(session), member["id"], now)
        )
    return {
        "session": session,
        "member_id": member["id"],
        "organiser": bool(member["organiser"]),
    }


def authenticate(db, now, session):
    """Return the member row behind a session, or refuse."""
    member = session and db.execute(
        "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
        "WHERE s.hash = ? AND s.last_used > ?",
        (_hash(session), now - SESSION_IDLE_LIFETIME),
    ).fetchone()
    if not member:
        raise Refused(401, "please log in")
    db.execute("UPDATE sessions SET last_used = ? WHERE hash = ?", (now, _hash(session)))
    return member


def log_out(db, session):
    db.execute("DELETE FROM sessions WHERE hash = ?", (_hash(session),))


def revoke_all(db, member_id):
    db.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))
    db.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))
