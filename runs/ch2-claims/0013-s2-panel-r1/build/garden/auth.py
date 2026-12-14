"""Emailed login links and sessions. Only hashes of tokens are stored."""

import hashlib
import secrets
from datetime import timedelta

from . import fields, mail, members
from .clock import stamp
from .errors import Refused

LINK_LIFE = timedelta(minutes=30)
TREASURER_SESSION = timedelta(hours=8)
MEMBER_SESSION = timedelta(days=30)
LINKS_PER_HOUR = 10


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def request_link(app, request):
    member = members.find_by_email(app.db, fields.email(request.body.get("email")))
    if member is None or not member["active"]:
        raise Refused(404, "That address is not on the members list. Please ask the treasurer.")
    now = app.clock.now()
    recent = app.db.execute(
        "SELECT COUNT(*) FROM login_requests WHERE member_id = ? AND at > ? AND at <= ?",
        (member["id"], stamp(now - timedelta(hours=1)), stamp(now))).fetchone()[0]
    if recent >= LINKS_PER_HOUR:
        raise Refused(429, "Too many login links requested. Use the newest one, or wait an hour.")
    app.db.execute("INSERT INTO login_requests VALUES (?, ?)", (member["id"], stamp(now)))

    token = secrets.token_urlsafe(32)
    # Only the newest link works.
    app.db.execute("DELETE FROM login_tokens WHERE member_id = ?", (member["id"],))
    app.db.execute("INSERT INTO login_tokens VALUES (?, ?, ?)",
                   (_hash(token), member["id"], stamp(now + LINK_LIFE)))
    mail.queue(app.db, member["email"], "login", "Your login link",
               f"Hello {member['name']},\n\nUse this link to log in. It works once, "
               f"for 30 minutes.\n\n{app.site_url}/login?token={token}\n")
    return 200, {}


def log_in(app, request):
    token = fields.text(request.body.get("token"), "token", 200)
    now = app.clock.now()
    row = app.db.execute("SELECT * FROM login_tokens WHERE hash = ? AND expires > ?",
                         (_hash(token), stamp(now))).fetchone()
    if row is None:
        raise Refused(401, "that link is used up or out of date; please ask for a new one")
    member = members.get_active(app.db, row["member_id"])
    app.db.execute("DELETE FROM login_tokens WHERE hash = ?", (row["hash"],))

    session = secrets.token_urlsafe(32)
    life = TREASURER_SESSION if member["treasurer"] else MEMBER_SESSION
    app.db.execute("INSERT INTO sessions VALUES (?, ?, ?)",
                   (_hash(session), member["id"], stamp(now + life)))
    return 200, {"session": session, "member_id": member["id"],
                 "treasurer": bool(member["treasurer"])}


def log_out(app, request):
    app.db.execute("DELETE FROM sessions WHERE hash = ?", (_hash(request.session),))
    return 200, {}


def member_for(app, session):
    row = app.db.execute(
        "SELECT members.* FROM sessions JOIN members ON members.id = sessions.member_id"
        " WHERE sessions.hash = ? AND sessions.expires > ? AND members.active",
        (_hash(session), stamp(app.clock.now()))).fetchone()
    if row is None:
        raise Refused(401, "please log in")
    return row
