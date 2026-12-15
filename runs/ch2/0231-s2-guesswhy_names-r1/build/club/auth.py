"""Login links, sessions and the login-request limit."""

import hashlib
import secrets
from datetime import timedelta

from .clock import format_time, parse_time
from .context import normalise_email
from .errors import bad_request, unauthorised

LOGIN_URL = "https://club.example/login?token="
BAD_LINK = "This link doesn't work. Ask for a new one."
NOT_LOGGED_IN = "You need to log in to do that."


def _digest(secret):
    return hashlib.sha256(secret.encode()).hexdigest()


class AuthService:
    def __init__(self, ctx):
        self.ctx = ctx

    def request_link(self, body):
        """Always looks the same from outside, whoever asks."""
        address = body.get("email")
        if not isinstance(address, str) or not address.strip():
            raise bad_request("Please give the email address to send the login link to.")
        ctx, config = self.ctx, self.ctx.config
        now = ctx.clock.now()
        key = normalise_email(address)
        window_start = now - timedelta(minutes=config.login_window_minutes)
        recent = [t for t in ctx.data["login_requests"].get(key, []) if parse_time(t) > window_start]
        if len(recent) >= config.login_requests_per_window:
            ctx.data["login_requests"][key] = recent
            return
        recent.append(format_time(now))
        ctx.data["login_requests"][key] = recent

        member = ctx.find_member_by_email(address)
        if member is None or not member["active"]:
            return
        token = secrets.token_urlsafe(32)
        ctx.data["login_links"][_digest(token)] = {
            "member_id": member["id"],
            "expires": format_time(now + timedelta(days=config.login_link_days)),
        }
        ctx.mailer.queue("login", member["email"], {
            "name": member["name"], "link": LOGIN_URL + token, "valid_days": config.login_link_days,
        }, reply_to=[])

    def log_in(self, body):
        token = body.get("token")
        link = self.ctx.data["login_links"].get(_digest(token)) if isinstance(token, str) else None
        now = self.ctx.clock.now()
        member = self.ctx.data["members"].get(str(link["member_id"])) if link else None
        if not link or parse_time(link["expires"]) <= now or not member or not member["active"]:
            raise unauthorised(BAD_LINK)
        session = secrets.token_urlsafe(32)
        self.ctx.data["sessions"][_digest(session)] = {
            "member_id": member["id"],
            "expires": format_time(now + timedelta(days=self.ctx.config.session_days)),
        }
        return {"session": session, "member_id": member["id"], "organiser": member["organiser"]}

    def authenticate(self, header):
        """The active member behind an Authorization header, or 401."""
        if not header or not header.startswith("Bearer "):
            raise unauthorised(NOT_LOGGED_IN)
        session = self.ctx.data["sessions"].get(_digest(header[len("Bearer "):].strip()))
        if session and parse_time(session["expires"]) > self.ctx.clock.now():
            member = self.ctx.data["members"].get(str(session["member_id"]))
            if member and member["active"]:
                return member
        raise unauthorised("Your session has ended. Please log in again with a new link.")

    def log_out(self, header):
        self.ctx.data["sessions"].pop(_digest(header[len("Bearer "):].strip()), None)

    def end_member_access(self, member_id):
        for table in ("sessions", "login_links"):
            entries = self.ctx.data[table]
            for key in [k for k, v in entries.items() if v["member_id"] == member_id]:
                del entries[key]

    def purge_expired(self):
        """Forget old sessions, links and request counts. Returns True if anything went."""
        now = self.ctx.clock.now()
        data = self.ctx.data
        before = (len(data["sessions"]), len(data["login_links"]), len(data["login_requests"]))
        for table in ("sessions", "login_links"):
            for key in [k for k, v in data[table].items() if parse_time(v["expires"]) <= now]:
                del data[table][key]
        start = now - timedelta(minutes=self.ctx.config.login_window_minutes)
        for key in list(data["login_requests"]):
            kept = [t for t in data["login_requests"][key] if parse_time(t) > start]
            if kept:
                data["login_requests"][key] = kept
            else:
                del data["login_requests"][key]
        return before != (len(data["sessions"]), len(data["login_links"]), len(data["login_requests"]))
