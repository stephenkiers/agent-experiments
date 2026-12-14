"""Login links and sessions."""
import hashlib
import secrets

from . import audit, emails, fields, roster
from .errors import Refused

HOUR = 3600
DAY = 24 * HOUR
LINK_LIFE = 7 * DAY  # a link can be used more than once in this time
SESSION_LIFE = 90 * DAY  # from logging in, however much it is used
LINKS_PER_HOUR = 3


def _hash(secret):
    # Only hashes are stored, so a copy of the database cannot be used to log in.
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def request_login(tx, body):
    """Email a login link. The reply is always the same, so that nobody can
    find out who is a member or whether the hourly limit has been reached."""
    address = fields.email(body)
    tx.run("DELETE FROM login_tokens WHERE expires_at <= ?", tx.now)
    tx.run("DELETE FROM login_requests WHERE requested_at <= ?", tx.now - HOUR)
    # Counted for every address, member or not.
    recent = tx.one("SELECT COUNT(*) FROM login_requests WHERE address = ?", address.lower())[0]
    if recent >= LINKS_PER_HOUR:
        return 200, {}
    tx.run("INSERT INTO login_requests VALUES (?, ?)", address.lower(), tx.now)
    member = tx.one("SELECT * FROM members WHERE email = ? AND former = 0", address)
    if member:
        token = secrets.token_urlsafe(32)
        tx.run("INSERT INTO login_tokens VALUES (?, ?, ?)",
               _hash(token), member["id"], tx.now + LINK_LIFE)
        emails.login(tx, member, token)
    return 200, {}


def login(tx, body):
    token = body.get("token")
    row = None
    if isinstance(token, str):
        row = tx.one("SELECT * FROM login_tokens WHERE token_hash = ? AND expires_at > ?",
                     _hash(token), tx.now)
    if row is None:
        raise Refused(401, "that login link is wrong or too old; ask for a new one")
    member = roster.current_member(tx, row["member_id"])
    session = secrets.token_urlsafe(32)
    tx.run("DELETE FROM sessions WHERE created_at <= ?", tx.now - SESSION_LIFE)
    tx.run("INSERT INTO sessions VALUES (?, ?, ?)", _hash(session), member["id"], tx.now)
    return 200, {"session": session, "member_id": member["id"],
                 "organiser": bool(member["organiser"])}


def member_for_session(tx, session):
    member = tx.one(
        "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
        "WHERE s.session_hash = ? AND s.created_at > ? AND m.former = 0",
        _hash(session), tx.now - SESSION_LIFE)
    if member is None:
        raise Refused(401, "please log in")
    return member


def logout(tx, session):
    member_for_session(tx, session)
    tx.run("DELETE FROM sessions WHERE session_hash = ?", _hash(session))
    return 200, {}


def end_all_logins(tx, member_id):
    """Every session, and every link that could start another."""
    tx.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    tx.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)


def logout_everywhere(tx, user, body):
    end_all_logins(tx, user["id"])
    return 200, {}


def sign_out_member(tx, user, body, member_id):
    roster.current_member(tx, member_id)
    end_all_logins(tx, member_id)
    audit.record(tx, user, "member_signed_out", member_id)
    return 200, {}
