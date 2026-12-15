"""Login links, sessions, and the rate limit on asking for links."""
import datetime as dt
import hashlib
import secrets

from .clock import format_utc, parse_utc
from .context import normalise_email
from .errors import ApiError

LINK_REPLY = {"message": "If that address belongs to a member, a login link has been sent."}
BAD_LINK = "This login link is not valid. Please ask for a new one."
LOGIN_AGAIN = "Please log in again."


def _digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


class Auth:
    def __init__(self, ctx):
        self.ctx = ctx

    def new_link(self, member):
        """A login link token for `member`; valid for login_link_days, reusable."""
        token = secrets.token_urlsafe(32)
        expires = self.ctx.now() + dt.timedelta(days=self.ctx.config.login_link_days)
        self.ctx.store.data["login_tokens"][_digest(token)] = {
            "member_id": member["id"], "expires_at": format_utc(expires)}
        return token

    def link_for(self, token):
        return f"{self.ctx.config.login_url}?token={token}"

    def request_link(self, email):
        """Always the same reply. At most N links per address per hour, members or not."""
        ctx = self.ctx
        key = normalise_email(email)
        now = ctx.now()
        hour_ago = now - dt.timedelta(hours=1)
        requests = ctx.store.data["login_requests"]
        for address in list(requests):
            requests[address] = [t for t in requests[address] if parse_utc(t) > hour_ago]
            if not requests[address]:
                del requests[address]
        recent = requests.get(key, [])
        if len(recent) >= ctx.config.login_link_limit_per_hour:
            return
        requests[key] = recent + [format_utc(now)]
        member = ctx.member_by_email(key)
        if member and member["active"]:
            token = self.new_link(member)
            ctx.mailer.queue("login", member["email"], "login",
                             ctx.mailer.values(member, link=self.link_for(token)))

    def login(self, token):
        ctx = self.ctx
        record = ctx.store.data["login_tokens"].get(_digest(token))
        member = ctx.member(record["member_id"]) if record else None
        if (not record or parse_utc(record["expires_at"]) <= ctx.now()
                or not member or not member["active"]):
            raise ApiError(401, BAD_LINK)
        session = secrets.token_urlsafe(32)
        expires = ctx.now() + dt.timedelta(days=ctx.config.session_days)
        ctx.store.data["sessions"][_digest(session)] = {
            "member_id": member["id"], "expires_at": format_utc(expires)}
        return {"session": session, "member_id": member["id"],
                "organiser": member["organiser"]}

    @staticmethod
    def bearer(header):
        if header and header.lower().startswith("bearer "):
            return header[7:].strip()
        return None

    def authenticate(self, header):
        """The signed-in member for an Authorization header, or a 401."""
        token = self.bearer(header)
        record = self.ctx.store.data["sessions"].get(_digest(token)) if token else None
        member = self.ctx.member(record["member_id"]) if record else None
        if (not record or parse_utc(record["expires_at"]) <= self.ctx.now()
                or not member or not member["active"]):
            raise ApiError(401, LOGIN_AGAIN)
        return member

    def logout(self, header):
        self.ctx.store.data["sessions"].pop(_digest(self.bearer(header)), None)

    def prune(self):
        """Forget expired links and sessions."""
        now = self.ctx.now()
        for table in ("login_tokens", "sessions"):
            records = self.ctx.store.data[table]
            for key in [k for k, r in records.items() if parse_utc(r["expires_at"]) <= now]:
                del records[key]
