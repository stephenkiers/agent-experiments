"""Login links and sessions. Only hashes of tokens are stored."""

import hashlib
import secrets
from datetime import timedelta

from . import clock, notify
from .db import one
from .errors import Refused, bad
from .mail import LOGIN_URL


def _hash(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def _issue(conn, table, member_id, expires):
    token = secrets.token_urlsafe(32)
    conn.execute(f"INSERT INTO {table} VALUES (?,?,?)",
                 (_hash(token), member_id, clock.stamp(expires)))
    return token


def _holder(conn, table, token, now):
    return one(
        conn,
        f"SELECT m.* FROM {table} t JOIN members m ON m.id = t.member_id"
        " WHERE t.token_hash = ? AND t.expires_at > ? AND m.active = 1",
        _hash(token), clock.stamp(now))


def request_link(app, conn, email, now):
    """Says nothing about whether the address belongs to a member."""
    if not isinstance(email, str):
        raise bad("An email address is needed.")
    key = "".join(email.split()).casefold()[:254]
    conn.execute("DELETE FROM login_requests WHERE at <= ?",
                 (clock.stamp(now - timedelta(hours=1)),))
    recent = one(conn, "SELECT COUNT(*) FROM login_requests WHERE email_key = ?", key)[0]
    if recent >= app.settings["login_links_per_hour"]:
        return
    conn.execute("INSERT INTO login_requests VALUES (?,?)", (key, clock.stamp(now)))
    row = one(conn, "SELECT * FROM members WHERE email_key = ? AND active = 1", key)
    if row is None:
        return
    expires = now + timedelta(days=app.settings["login_link_days"])
    token = _issue(conn, "login_tokens", row["id"], expires)
    notify.member(app, conn, "login", row["id"], link=f"{LOGIN_URL}?token={token}")


def log_in(app, conn, token, now):
    row = _holder(conn, "login_tokens", token, now) if isinstance(token, str) else None
    if row is None:
        raise Refused("not_logged_in", "That link does not work or has expired. Ask for a new one.")
    expires = now + timedelta(days=app.settings["session_days"])
    session = _issue(conn, "sessions", row["id"], expires)
    return {"session": session, "member_id": row["id"], "organiser": bool(row["organiser"])}


def member_for(conn, session, now):
    row = _holder(conn, "sessions", session, now) if session else None
    if row is None:
        raise Refused("not_logged_in", "Please log in.")
    return row


def log_out(conn, session):
    conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash(session),))


def log_out_everywhere(conn, member_id):
    """Also stops emailed links, which a lost phone could use to get back in."""
    conn.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))
    conn.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))
