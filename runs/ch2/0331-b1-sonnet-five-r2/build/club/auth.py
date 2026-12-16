"""Who is calling: bearer sessions, or (AUTH=header) a trusted header.

Only members who are active can be identified, so switching someone off logs
them out at once.
"""
import hashlib
import secrets
from datetime import timedelta

from . import emails
from .clock import to_iso
from .errors import Refusal, StartupError

MODES = ("link", "header")


def check_mode(mode):
    if mode not in MODES:
        raise StartupError(f"AUTH must be one of {', '.join(MODES)}, not {mode!r}")
    return mode


def token_hash(token):
    """Tokens are stored only as hashes."""
    return hashlib.sha256(token.encode("utf-8", "surrogateescape")).hexdigest()


def login_mail_label(member_id):
    """The `about` label on login emails, so unsent ones can be withdrawn."""
    return f"login:{member_id}"


def create_session(db, member_id, now, days):
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE expires_at <= ?", (to_iso(now),))
    db.execute("INSERT INTO sessions (token_hash, member_id, expires_at) VALUES (?, ?, ?)",
               (token_hash(token), member_id, to_iso(now + timedelta(days=days))))
    return token


def end_session(db, hashed_token):
    db.execute("DELETE FROM sessions WHERE token_hash = ?", (hashed_token,))


def end_all_sessions(db, member_id):
    db.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))


def identify(db, mode, headers, now):
    """Return (member row, session hash or None), or refuse with not_logged_in."""
    member = session = None
    if mode == "header":
        address = headers.get("X-Member-Email", "")
        try:  # the server reads headers as Latin-1; addresses arrive as UTF-8
            address = address.encode("latin-1").decode("utf-8")
        except UnicodeError:
            pass
        member = db.execute("SELECT * FROM members WHERE email_key = ? AND active = 1",
                            (emails.key(address),)).fetchone()
    else:
        scheme, _, token = headers.get("Authorization", "").partition(" ")
        if scheme.lower() == "bearer" and token.strip():
            session = token_hash(token.strip())
            member = db.execute(
                "SELECT members.* FROM sessions JOIN members ON members.id = sessions.member_id "
                "WHERE token_hash = ? AND expires_at > ? AND active = 1",
                (session, to_iso(now))).fetchone()
    if member is None:
        raise Refusal("not_logged_in", "Please log in.")
    return member, session
