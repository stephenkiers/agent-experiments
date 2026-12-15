"""Logging in: login links by email, and sessions.

- A member asks for a link by email. The reply is always the same, so nobody
  can tell who is a member. At most 3 links per address per hour are sent.
- A link works for 7 days and can be used more than once.
- Exchanging a link gives a session that lasts 90 days. Each session can be
  ended on its own (POST /logout) or all at once (POST /logout/all).
"""

import hashlib
import secrets
from datetime import timedelta

from .errors import ApiError
from .mail import club_contact_list, queue
from .people import find_by_email, get_member, parse_email
from .timeutil import fmt_utc, parse_utc


def _digest(secret):
    """Tokens are stored only as a digest, so the state file cannot be used to log in."""
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def _prune(state, now):
    state["login_tokens"] = {
        k: v for k, v in state["login_tokens"].items() if parse_utc(v["expires_at"]) > now
    }
    state["sessions"] = {
        k: v for k, v in state["sessions"].items() if parse_utc(v["expires_at"]) > now
    }
    state["login_requests"] = [
        r for r in state["login_requests"] if parse_utc(r["at"]) > now - timedelta(hours=1)
    ]


def request_link(ctx, state, email_raw):
    """Email a login link if this address belongs to an active member and the hourly limit allows."""
    email = parse_email(email_raw)
    _prune(state, ctx.now)
    key = _digest(email)
    if sum(1 for r in state["login_requests"] if r["email"] == key) >= ctx.settings["login_links_per_hour"]:
        return  # over the limit: say nothing, send nothing
    # Counted whether or not the address is a member, so the limit can't be used to find members.
    state["login_requests"].append({"email": key, "at": fmt_utc(ctx.now)})

    member = find_by_email(state, email)
    if member is None or not member["active"]:
        return
    token = secrets.token_urlsafe(32)
    state["login_tokens"][_digest(token)] = {
        "member_id": member["id"],
        "expires_at": fmt_utc(ctx.now + timedelta(days=ctx.settings["login_link_days"])),
    }
    link = f"{ctx.settings['site_url']}/login?token={token}"
    queue(
        ctx,
        state,
        "login",
        email,
        {"member_name": member["name"], "link": link},
        club_contact_list(ctx.settings),
    )


def exchange_link(ctx, state, token):
    """Turn a login link's token into a session."""
    if not isinstance(token, str) or not token:
        raise ApiError(400, "Please give the token from your login link.")
    _prune(state, ctx.now)
    if _digest(token) not in state["login_tokens"]:
        raise ApiError(401, "That login link has expired or isn't valid. Please ask for a new one.")
    member = get_member(state, state["login_tokens"][_digest(token)]["member_id"])
    if member is None or not member["active"]:
        raise ApiError(403, "This account is no longer active, so it can't log in.")
    session = secrets.token_urlsafe(32)
    state["sessions"][_digest(session)] = {
        "member_id": member["id"],
        "expires_at": fmt_utc(ctx.now + timedelta(days=ctx.settings["session_days"])),
    }
    return {"session": session, "member_id": member["id"], "organiser": member["organiser"]}


def current_member(ctx, state, authorization):
    """The member a request is for, from its 'Authorization: Bearer <session>' header.

    Returns (member, session token). Raises ApiError(401) if there is no valid session.
    """
    scheme, _, token = (authorization or "").partition(" ")
    token = token.strip()
    if scheme.lower() != "bearer" or not token:
        raise ApiError(401, "Please log in first.")
    _prune(state, ctx.now)
    session = state["sessions"].get(_digest(token))
    member = get_member(state, session["member_id"]) if session else None
    if member is None or not member["active"]:
        raise ApiError(401, "Your session has ended. Please log in again.")
    return member, token


def end_session(state, token):
    state["sessions"].pop(_digest(token), None)


def end_all_sessions(state, member_id):
    state["sessions"] = {k: v for k, v in state["sessions"].items() if v["member_id"] != member_id}
