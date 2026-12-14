"""Login links and sessions. Only hashes of tokens are stored."""

import hashlib
import secrets
from datetime import timedelta

from . import fields, mail
from .clock import format_time
from .errors import Refused, forbidden, not_found

LINK_LIFETIME = timedelta(minutes=30)
LINKS_PER_HOUR = 5
STAFF_SESSION = timedelta(hours=8)  # treasurers and the examiner
MEMBER_SESSION = timedelta(days=30)


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def request_link(app, conn, body):
    address = fields.email_address(body)
    member = conn.execute(
        "SELECT * FROM members WHERE email_key = ? AND NOT removed",
        (fields.email_key(address),),
    ).fetchone()
    if member is None:
        raise not_found(
            "That email address is not on the members' list; please ask the treasurer.", "email"
        )

    now = app.clock.now()
    recent = conn.execute(
        "SELECT COUNT(*) FROM login_requests WHERE member_id = ? AND at > ? AND at <= ?",
        (member["id"], format_time(now - timedelta(hours=1)), format_time(now)),
    ).fetchone()[0]
    if recent >= LINKS_PER_HOUR:
        raise Refused(
            429,
            "Too many login links have been asked for; please use the newest one or try again later.",
            "email",
        )

    token = secrets.token_urlsafe(32)
    expires = format_time(now + LINK_LIFETIME)
    conn.execute("INSERT INTO login_requests VALUES (?, ?)", (member["id"], format_time(now)))
    # Only the newest link works.
    conn.execute("DELETE FROM login_tokens WHERE member_id = ?", (member["id"],))
    conn.execute("INSERT INTO login_tokens VALUES (?, ?, ?)", (_hash(token), member["id"], expires))
    mail.queue(
        conn,
        member["email"],
        "login",
        "Your login link for the garden claims",
        f"Hello {member['name']},\n\nUse this link to log in. It works once, for 30 minutes.\n\n"
        f"{app.config.site_url}/login?token={token}\n",
        expires_at=expires,
    )
    return 200, {}


def log_in(app, conn, body):
    token = body.get("token")
    now = app.clock.now()
    row = None
    if isinstance(token, str):
        row = conn.execute(
            "SELECT members.* FROM login_tokens JOIN members ON members.id = member_id "
            "WHERE hash = ? AND expires_at > ? AND NOT removed",
            (_hash(token), format_time(now)),
        ).fetchone()
    if row is None:
        raise Refused(
            401, "That login link has expired or been used; please ask for a new one.", "token"
        )
    conn.execute("DELETE FROM login_tokens WHERE hash = ?", (_hash(token),))
    session = secrets.token_urlsafe(32)
    lifetime = STAFF_SESSION if row["treasurer"] or row["examiner"] else MEMBER_SESSION
    conn.execute(
        "INSERT INTO sessions VALUES (?, ?, ?)",
        (_hash(session), row["id"], format_time(now + lifetime)),
    )
    return 200, {
        "session": session,
        "member_id": row["id"],
        "treasurer": bool(row["treasurer"]),
        "examiner": bool(row["examiner"]),
    }


def current_member(app, conn, session):
    """The member this session belongs to, or a 401 refusal."""
    row = None
    if session:
        row = conn.execute(
            "SELECT members.* FROM sessions JOIN members ON members.id = member_id "
            "WHERE hash = ? AND expires_at > ? AND NOT removed",
            (_hash(session), format_time(app.clock.now())),
        ).fetchone()
    if row is None:
        raise Refused(401, "Please log in again.")
    return row


def log_out(conn, session):
    conn.execute("DELETE FROM sessions WHERE hash = ?", (_hash(session),))


def revoke(conn, member_id, keep_session=None):
    """End a member's sessions and unused login links."""
    conn.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))
    conn.execute(
        "DELETE FROM sessions WHERE member_id = ? AND hash != ?",
        (member_id, _hash(keep_session) if keep_session else ""),
    )


def require_treasurer(member):
    if not member["treasurer"]:
        raise forbidden("Only a treasurer can do that.")


def require_treasurer_or_examiner(member):
    if not (member["treasurer"] or member["examiner"]):
        raise forbidden("Only a treasurer or the examiner can see that.")
