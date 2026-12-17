"""Who is calling. The AUTH setting chooses how that is established.

link   - a member asks for a link by email and swaps its token for a session.
header - another system has already logged them in and sends X-Member-Email.
A new way of logging in is another class with the same three methods.
"""
import hashlib
import secrets
from datetime import timedelta

from . import mail, validate
from .clock import stamp
from .db import one
from .errors import Refused, StartupError, not_logged_in

LINK = "https://club.example/login?token="


def _hash(secret):
    # Only hashes are stored, so a copy of the database cannot be used to log in.
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def _bad_token():
    return Refused(401, "invalid_token", "That login link does not work. Please ask for a new one.")


def _active_member(ctx, address):
    return one(ctx.db, "SELECT * FROM members WHERE email_key = ? AND active",
               validate.email_key(address))


class LinkAuth:
    def request_link(self, ctx, address):
        """Silent either way, so nobody can find out who is in the club."""
        key = validate.email_key(address)
        hour_ago = stamp(ctx.now - timedelta(hours=1))
        ctx.db.execute("DELETE FROM link_requests WHERE at <= ?", (hour_ago,))
        recent = one(ctx.db, "SELECT COUNT(*) AS n FROM link_requests WHERE email_key = ?", key)["n"]
        if recent >= ctx.config.login_links_per_hour:
            return
        ctx.db.execute("INSERT INTO link_requests VALUES (?, ?)", (key, stamp(ctx.now)))
        member = _active_member(ctx, address)
        if not member:
            return
        token = secrets.token_urlsafe(32)
        expires = ctx.now + timedelta(days=ctx.config.login_link_days)
        ctx.db.execute("INSERT INTO tokens VALUES (?, ?, ?)", (_hash(token), member["id"], stamp(expires)))
        mail.queue(ctx, "login", member["email"], {"name": member["name"], "link": LINK + token},
                   member_id=member["id"])

    def log_in(self, ctx, token):
        row = one(ctx.db,
                  "SELECT m.* FROM tokens t JOIN members m ON m.id = t.member_id "
                  "WHERE t.hash = ? AND t.expires > ? AND m.active",
                  _hash(token), stamp(ctx.now))
        if not row:
            raise _bad_token()
        session = secrets.token_urlsafe(32)
        expires = ctx.now + timedelta(days=ctx.config.session_days)
        ctx.db.execute("INSERT INTO sessions VALUES (?, ?, ?)", (_hash(session), row["id"], stamp(expires)))
        return {"session": session, "member_id": row["id"], "organiser": bool(row["organiser"])}

    def identify(self, ctx, headers):
        scheme, _, session = headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not session:
            raise not_logged_in()
        member = one(ctx.db,
                     "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id "
                     "WHERE s.hash = ? AND s.expires > ? AND m.active",
                     _hash(session.strip()), stamp(ctx.now))
        if not member:
            raise not_logged_in()
        return member

    def log_out(self, ctx, headers, member, everywhere):
        if everywhere:
            ctx.db.execute("DELETE FROM sessions WHERE member_id = ?", (member["id"],))
        else:
            session = headers.get("Authorization", "").partition(" ")[2].strip()
            ctx.db.execute("DELETE FROM sessions WHERE hash = ?", (_hash(session),))


class HeaderAuth:
    """Trusts X-Member-Email: only safe when nothing can reach the service except through that login."""

    def request_link(self, ctx, address):
        pass

    def log_in(self, ctx, token):
        raise _bad_token()

    def identify(self, ctx, headers):
        # Header bytes arrive as Latin-1; addresses with accents are sent as UTF-8.
        address = headers.get("X-Member-Email", "").encode("latin-1").decode("utf-8", "replace")
        member = _active_member(ctx, address)
        if not member:
            raise not_logged_in()
        return member

    def log_out(self, ctx, headers, member, everywhere):
        pass  # the other system owns the login


def choose(setting):
    kinds = {"link": LinkAuth, "header": HeaderAuth}
    if (setting or "link") not in kinds:
        raise StartupError("setting AUTH must be 'link' or 'header'")
    return kinds[setting or "link"]()
