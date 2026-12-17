"""Who is calling.

Two ways to identify the caller, chosen by the ``AUTH`` setting:

* ``link`` (default): members log in with an emailed link and get a session
  token, which every call carries as ``Authorization: Bearer <session>``.
* ``header``: a national login system in front of the service vouches for
  the member and passes their address in ``X-Member-Email``.  No links are
  sent.  The service must then only be reachable through that system.

Either way, the caller must be an active (not switched-off) member.

Login links (link mode only):

* Only active members get one; asking for a link always gets the same reply,
  so nobody can find out who is in the club.
* A link works as often as needed for ``login_link_days``.  Asking for a new
  one does not cancel older ones; each runs out on its own.
* At most ``login_links_per_hour`` requests per address in any hour are acted
  on, counting addresses that are not members too, so nobody can flood an
  inbox.  Further requests get the same reply but send nothing.
* Switching a member off, changing their address or "log out everywhere"
  kills their links and sessions at once.

Session and link tokens are random and only their SHA-256 hash is stored, so
a copy of the data folder cannot be used to log in.  The throttle stores only
a hash of each address asked about, not the address itself.
"""

import hashlib
import secrets
from datetime import timedelta

from . import members
from .clock import format_utc, parse_utc
from .errors import INVALID_TOKEN, NOT_ALLOWED, NOT_LOGGED_IN, ApiError
from .validate import normalise_email

MEMBER = "member"        # any logged-in member, organisers included
ORGANISER = "organiser"  # organisers only


def new_token():
    return secrets.token_urlsafe(32)


def token_key(token):
    """How a token is stored: its hash, never the token itself."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def start_session(state, member_id, now, days):
    """Create a session for a member and return its token."""
    token = new_token()
    state["sessions"][token_key(token)] = {
        "member_id": member_id,
        "created_at": format_utc(now),
        "expires_at": format_utc(now + timedelta(days=days)),
    }
    return token


def end_session(state, token):
    state["sessions"].pop(token_key(token), None)


def end_all_sessions(state, member_id):
    for key in [k for k, s in state["sessions"].items() if s["member_id"] == member_id]:
        del state["sessions"][key]


def drop_expired_sessions(state, now):
    for key in [k for k, s in state["sessions"].items() if parse_utc(s["expires_at"]) <= now]:
        del state["sessions"][key]


def issue_login_link(state, member_id, now, days):
    """Create a login link token for a member and return it.  Older links keep working."""
    token = new_token()
    state["login_links"][token_key(token)] = {
        "member_id": member_id,
        "created_at": format_utc(now),
        "expires_at": format_utc(now + timedelta(days=days)),
    }
    return token


def login_link_member_id(state, token, now):
    """The member id a still-valid login link belongs to, or None.  Links are reusable."""
    link = state["login_links"].get(token_key(token))
    if link is None or parse_utc(link["expires_at"]) <= now:
        return None
    return link["member_id"]


def drop_login_links(state, member_id):
    for key in [k for k, l in state["login_links"].items() if l["member_id"] == member_id]:
        del state["login_links"][key]


def log_out_everywhere(state, member_id):
    """End every session and kill every login link a member has."""
    end_all_sessions(state, member_id)
    drop_login_links(state, member_id)


def allow_login_request(state, address, now, per_hour):
    """Count a login-link request for ``address``; False if it is over the hourly limit.

    Only requests that are let through count, so a flood stops mattering an
    hour after it ends.
    """
    key = token_key(normalise_email(address))
    hour_ago = now - timedelta(hours=1)
    recent = [t for t in state["login_requests"].get(key, []) if parse_utc(t) > hour_ago]
    if len(recent) >= per_hour:
        state["login_requests"][key] = recent
        return False
    recent.append(format_utc(now))
    state["login_requests"][key] = recent
    return True


def tidy(state, now):
    """Forget expired sessions and links and throttle records older than an hour."""
    drop_expired_sessions(state, now)
    for key in [k for k, l in state["login_links"].items() if parse_utc(l["expires_at"]) <= now]:
        del state["login_links"][key]
    hour_ago = now - timedelta(hours=1)
    for key, times in list(state["login_requests"].items()):
        recent = [t for t in times if parse_utc(t) > hour_ago]
        if recent:
            state["login_requests"][key] = recent
        else:
            del state["login_requests"][key]


def bearer_token(headers):
    """The token from ``Authorization: Bearer <token>``, or None."""
    value = headers.get("Authorization", "")
    scheme, _, token = value.strip().partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


class Authenticator:
    def __init__(self, mode, clock):
        self.mode = mode
        self.clock = clock

    def identify(self, state, headers):
        """Return (member, session token or None) for the caller, or raise 401."""
        if self.mode == "header":
            address = headers.get("X-Member-Email", "").strip()
            if not address:
                raise ApiError(NOT_LOGGED_IN, "You are not logged in.")
            member = members.find_by_email(state, address)
            if member is None or not member["active"]:
                raise ApiError(INVALID_TOKEN, "That address is not a current member of the club.")
            return member, None

        token = bearer_token(headers)
        if token is None:
            raise ApiError(NOT_LOGGED_IN, "You are not logged in.")
        session = state["sessions"].get(token_key(token))
        if session is None or parse_utc(session["expires_at"]) <= self.clock.now():
            raise ApiError(INVALID_TOKEN, "Your session has ended. Please log in again.")
        member = members.get(state, session["member_id"])
        if member is None or not member["active"]:
            raise ApiError(INVALID_TOKEN, "Your session has ended. Please log in again.")
        return member, token

    @staticmethod
    def require(member, level):
        if level == ORGANISER and not member["organiser"]:
            raise ApiError(NOT_ALLOWED, "Only organisers can do that.")
