"""Emailed login links and logging out.

A link can be used any number of times until it expires, and asking for a new
one leaves the older ones working. With AUTH=header the national login does all
this, so no links are sent or accepted.
"""
import secrets
from datetime import timedelta

from .. import auth, emails
from ..clock import to_iso
from ..errors import Refusal
from ..web import MEMBER, PUBLIC

LINK = "https://club.example/login?token="
THROTTLE_WINDOW = timedelta(hours=1)


def register(app):
    config = app.config

    def request_link(request):
        """The reply is the same for every address, so it gives nothing away."""
        address = request.body.get("email")
        if not isinstance(address, str):
            raise Refusal("invalid_input", "Please give an email address.")
        if app.auth_mode != "link" or not emails.is_valid(address) or throttled(request, address):
            return {}
        db, now = request.db, request.now
        member = db.execute("SELECT * FROM members WHERE email_key = ? AND active = 1",
                            (emails.key(address),)).fetchone()
        if member:
            token = secrets.token_urlsafe(32)
            expires = now + timedelta(days=config.login_link_days)
            db.execute("DELETE FROM login_links WHERE expires_at <= ?", (to_iso(now),))
            db.execute("INSERT INTO login_links (token_hash, member_id, expires_at) VALUES (?, ?, ?)",
                       (auth.token_hash(token), member["id"], to_iso(expires)))
            app.mailer.queue(db, "login", member["email"], {"name": member["name"], "link": LINK + token},
                             expires_at=expires, about=auth.login_mail_label(member["id"]))
        return {}

    def throttled(request, address):
        """Count this request, unless the address has had its share for the hour.

        Addresses that are not members are counted too.
        """
        db, now = request.db, request.now
        hashed = auth.token_hash(emails.key(address))
        db.execute("DELETE FROM link_requests WHERE at <= ?", (to_iso(now - THROTTLE_WINDOW),))
        count = db.execute("SELECT COUNT(*) FROM link_requests WHERE email_hash = ?", (hashed,)).fetchone()[0]
        if count >= config.login_links_per_hour:
            return True
        db.execute("INSERT INTO link_requests (email_hash, at) VALUES (?, ?)", (hashed, to_iso(now)))
        return False

    def log_in(request):
        token = request.body.get("token")
        if not isinstance(token, str) or not token.strip():
            raise Refusal("invalid_input", "Please give the token from the login link.")
        member = None
        if app.auth_mode == "link":
            member = request.db.execute(
                "SELECT members.* FROM login_links JOIN members ON members.id = login_links.member_id "
                "WHERE token_hash = ? AND expires_at > ? AND active = 1",
                (auth.token_hash(token.strip()), to_iso(request.now))).fetchone()
        if member is None:
            raise Refusal("invalid_token", "That login link does not work any more. Please ask for a new one.")
        session = auth.create_session(request.db, member["id"], request.now, config.session_days)
        return {"session": session, "member_id": member["id"], "organiser": bool(member["organiser"])}

    def log_out(request):
        if request.session:  # there is none with AUTH=header
            auth.end_session(request.db, request.session)
        return {}

    def log_out_everywhere(request):
        auth.end_all_sessions(request.db, request.member["id"])
        return {}

    app.router.add("POST", "/login/request", request_link, PUBLIC)
    app.router.add("POST", "/login", log_in, PUBLIC)
    app.router.add("POST", "/logout", log_out, MEMBER)
    app.router.add("POST", "/logout/all", log_out_everywhere, MEMBER)
