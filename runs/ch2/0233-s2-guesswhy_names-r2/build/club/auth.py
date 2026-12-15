"""Login by emailed link, sessions, and who may do what."""

import secrets

from .errors import bad_input, forbidden, unauthorised
from .members import find_by_email, normalise_email

LINK_BASE = "https://club.example/login?token="


def request_link(ctx, actor, params, query, body):
    """Always answers 200 {}, so nobody can learn who is a member or whether they were limited."""
    address = body.get("email")
    if not isinstance(address, str) or not address.strip():
        raise bad_input("Please give the email address you want a login link for.")
    key = normalise_email(address)
    stamp = ctx.now.timestamp()
    recent = [t for t in ctx.state["link_requests"].get(key, []) if t > stamp - 3600]
    if len(recent) >= ctx.cfg["login_links_per_hour"]:
        ctx.state["link_requests"][key] = recent
        return 200, {}
    ctx.state["link_requests"][key] = recent + [stamp]
    member = find_by_email(ctx, address)
    if member and member["active"]:
        token = secrets.token_urlsafe(32)
        ctx.state["tokens"][token] = {
            "member_id": member["id"],
            "expires": stamp + ctx.cfg["login_link_days"] * 86400,
        }
        ctx.mailer.send("login", member, link=LINK_BASE + token)
    return 200, {}


def login(ctx, actor, params, query, body):
    token = body.get("token")
    record = ctx.state["tokens"].get(token) if isinstance(token, str) else None
    member = ctx.member(record["member_id"]) if record else None
    if not record or record["expires"] <= ctx.now.timestamp() or not member or not member["active"]:
        raise unauthorised("This login link has expired or is not valid, so please ask for a new one.")
    session = secrets.token_urlsafe(32)
    ctx.state["sessions"][session] = {
        "member_id": member["id"],
        "expires": ctx.now.timestamp() + ctx.cfg["session_days"] * 86400,
    }
    return 200, {"session": session, "member_id": member["id"], "organiser": member["organiser"]}


def logout(ctx, actor, params, query, body):
    ctx.state["sessions"].pop(params["_session"], None)
    return 200, {}


def authenticate(ctx, header):
    """The member for an Authorization header, and the session; or 401."""
    prefix = "Bearer "
    token = header[len(prefix):].strip() if header and header.startswith(prefix) else None
    record = ctx.state["sessions"].get(token) if token else None
    member = ctx.member(record["member_id"]) if record else None
    if not record or record["expires"] <= ctx.now.timestamp() or not member or not member["active"]:
        raise unauthorised("You are not logged in or your login has expired, so please ask for a new login link.")
    return member, token


def require_organiser(member):
    if not member["organiser"]:
        raise forbidden("Only an organiser can do that.")
