"""Login by emailed link, and sessions."""

import hashlib
import secrets
from datetime import timedelta

from . import mail, members
from .clock import stamp
from .errors import Refused, bad_request, not_found

LINK_LIFETIME = timedelta(minutes=30)
LINKS_PER_HOUR = 5
MEMBER_SESSION = timedelta(days=30)
OFFICER_SESSION = timedelta(hours=8)  # treasurers and the examiner
LINK = "https://garden.example/login?token="


def _hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def request_link(ctx, email):
    if not isinstance(email, str) or not email.strip():
        raise bad_request("Give your email address.")
    member = members.find_by_email(ctx, email)
    if not member:
        raise not_found("That address is not on the member list. Please ask the treasurer.")

    hour_ago = stamp(ctx.now - timedelta(hours=1))
    ctx.db.execute("DELETE FROM login_requests WHERE at <= ?", (hour_ago,))
    (recent,) = ctx.db.execute(
        "SELECT COUNT(*) FROM login_requests WHERE member_id = ?", (member["id"],)
    ).fetchone()
    if recent >= LINKS_PER_HOUR:
        raise Refused(429, "You have asked for several links already. Please wait an hour and try again.")

    cancel_links(ctx, member["id"])  # only the newest link works
    token = secrets.token_urlsafe(32)
    ctx.db.execute("INSERT INTO login_requests VALUES (?, ?)", (member["id"], stamp(ctx.now)))
    ctx.db.execute(
        "INSERT INTO login_tokens VALUES (?, ?, ?)",
        (_hash(token), member["id"], stamp(ctx.now + LINK_LIFETIME)),
    )
    mail.queue(
        ctx,
        member,
        "login",
        "Your login link for garden claims",
        f"Use this link to log in. It works once, for 30 minutes.\n\n{LINK}{token}\n\n"
        "If you did not ask for it, you can ignore this email.",
    )


def log_in(ctx, token):
    refused = Refused(401, "That login link is no longer good. Please ask for a new one.")
    if not isinstance(token, str):
        raise refused
    row = ctx.db.execute(
        "SELECT * FROM login_tokens WHERE token_hash = ? AND expires_at > ?",
        (_hash(token), stamp(ctx.now)),
    ).fetchone()
    member = row and members.current(ctx, row["member_id"])
    if not member:
        raise refused
    ctx.db.execute("DELETE FROM login_tokens WHERE token_hash = ?", (row["token_hash"],))

    session = secrets.token_urlsafe(32)
    officer = member["treasurer"] or member["examiner"]
    lifetime = OFFICER_SESSION if officer else MEMBER_SESSION
    ctx.db.execute(
        "INSERT INTO sessions VALUES (?, ?, ?)",
        (_hash(session), member["id"], stamp(ctx.now + lifetime)),
    )
    return {
        "session": session,
        "member_id": member["id"],
        "treasurer": bool(member["treasurer"]),
        "examiner": bool(member["examiner"]),
    }


def member_for_session(ctx, session):
    row = session and ctx.db.execute(
        "SELECT member_id FROM sessions WHERE token_hash = ? AND expires_at > ?",
        (_hash(session), stamp(ctx.now)),
    ).fetchone()
    member = row and members.current(ctx, row["member_id"])
    if not member:
        raise Refused(401, "Please log in.")
    return member


def log_out(ctx, session):
    ctx.db.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash(session),))


def end_sessions(ctx, member_id):
    ctx.db.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))


def cancel_links(ctx, member_id):
    ctx.db.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))
    mail.cancel_login_mail(ctx, member_id)
