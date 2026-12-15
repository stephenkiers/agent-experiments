"""Login links, sessions and who is calling.

Tokens and sessions are stored only as SHA-256 hashes. Asking for a link always gets the same
reply, member or not, so nobody can find out who is in the club."""
import hashlib
import secrets
from datetime import timedelta
from urllib.parse import quote

from . import mail
from .errors import bad_request, forbidden, unauthorised
from .model import find_by_email, normalise_email
from .timeutil import format_time, parse_time

REQUEST_REPLY = {"message": "If that address belongs to a member, a login link has been emailed."}
HOUR = 3600


def _hash(secret):
    return hashlib.sha256(secret.encode()).hexdigest()


def _issue(ctx, table, member, days):
    secret = secrets.token_urlsafe(32)
    ctx.state[table][_hash(secret)] = {
        "member_id": member["id"], "expires": format_time(ctx.now() + timedelta(days=days))}
    return secret


def request_login(ctx, data):
    address = normalise_email(data.get("email"))
    if address is None:
        raise bad_request("Please give an email address.")
    now = ctx.now().timestamp()
    recent = [t for t in ctx.state["login_requests"].get(address, []) if t > now - HOUR]
    allowed = len(recent) < ctx.config.login_links_per_hour
    if allowed:  # addresses that are not members are counted too
        recent.append(now)
    ctx.state["login_requests"][address] = recent
    member = find_by_email(ctx, address)
    if allowed and member and member["active"]:
        token = _issue(ctx, "tokens", member, ctx.config.login_link_days)
        link = f"{ctx.config.login_link_base}?token={quote(token)}"
        mail.enqueue(ctx, member["email"], "login", {
            "name": member["name"], "link": link, "valid_days": ctx.config.login_link_days},
            reply_to=[ctx.config.club_contact] if ctx.config.club_contact else [])
    return REQUEST_REPLY


def _live_member(ctx, table, secret):
    record = ctx.state[table].get(_hash(secret)) if isinstance(secret, str) else None
    if record is None or parse_time(record["expires"]) <= ctx.now():
        return None
    member = ctx.state["members"].get(str(record["member_id"]))
    return member if member and member["active"] else None


def login(ctx, data):
    member = _live_member(ctx, "tokens", data.get("token"))
    if member is None:
        raise unauthorised("That login link is wrong or has expired. Please ask for a new one.")
    session = _issue(ctx, "sessions", member, ctx.config.session_days)
    return {"session": session, "member_id": member["id"], "organiser": member["organiser"]}


def authenticate(ctx, header):
    """The member behind an 'Authorization: Bearer <session>' header."""
    prefix = "Bearer "
    secret = header[len(prefix):].strip() if header and header.startswith(prefix) else None
    member = _live_member(ctx, "sessions", secret) if secret else None
    if member is None:
        raise unauthorised("You are not logged in, or your session has ended. "
                           "Please ask for a new login link.")
    return member


def require_organiser(member):
    if not member["organiser"]:
        raise forbidden()


def logout(ctx, header):
    ctx.state["sessions"].pop(_hash(header[len("Bearer "):].strip()), None)


def end_all_for(ctx, member_id):
    """Remove a member's sessions and login links (when they leave the club)."""
    for table in ("sessions", "tokens"):
        for key in [k for k, v in ctx.state[table].items() if v["member_id"] == member_id]:
            del ctx.state[table][key]


def prune(ctx):
    """Forget expired tokens, sessions and old login-request counts."""
    now = ctx.now()
    for table in ("sessions", "tokens"):
        for key in [k for k, v in ctx.state[table].items() if parse_time(v["expires"]) <= now]:
            del ctx.state[table][key]
    requests = ctx.state["login_requests"]
    for address in list(requests):
        requests[address] = [t for t in requests[address] if t > now.timestamp() - HOUR]
        if not requests[address]:
            del requests[address]
