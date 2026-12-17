"""Who is calling: login links, sessions, and the swappable way members are identified.

``AUTH=link`` (default): a member asks for a link (``POST /login/request``),
which is emailed to them; the token in it is exchanged for a session
(``POST /login``), and every other call carries
``Authorization: Bearer <session>``.

* Login links are kept in ``state["login_links"]`` and sessions in
  ``state["sessions"]``, both under the sha256 of the token, so a copy of the
  data folder does not hand out working logins.
* A link works for ``login_link_days`` and can be used any number of times
  (client answer Q24); a newer link does not cancel older ones (plan item 31).
* A session lasts ``session_days`` from logging in (plan item 32).
* ``state["login_throttle"]`` remembers, per address (hashed, so strangers'
  addresses are not kept), when links were asked for in the last hour, so no
  more than ``login_links_per_hour`` go to one address (client answer Q37).
* Switching a member off ends all their sessions and kills their links at once
  (``revoke_all``, plan item 27).

``AUTH=header``: the national login system in front of the service vouches for
the caller with ``X-Member-Email``; no links are sent. An address that is not a
current member is refused (plan item 53).

Handlers call ``ctx.member()`` or ``ctx.organiser()`` (see http.py), which use
``authenticate`` below.
"""

import hashlib
import secrets
from datetime import timedelta

from . import clock, members
from .errors import invalid_token, not_allowed, not_logged_in
from .store import register_section
from .validate import normalise_email

# Login links by sha256 of the token: {"member_id", "created_at", "expires_at"}.
register_section("login_links", {})
# Recent link requests by sha256 of the normalised address: [iso time, ...].
register_section("login_throttle", {})

THROTTLE_WINDOW = timedelta(hours=1)


def hash_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_token():
    return secrets.token_urlsafe(32)


# -- sessions --------------------------------------------------------------


def create_session(state, member_id, now, days):
    """Start a session for a member; returns the token to give them."""
    token = new_token()
    state["sessions"][hash_token(token)] = {
        "member_id": member_id,
        "created_at": clock.to_iso(now),
        "expires_at": clock.to_iso(now + timedelta(days=days)),
    }
    return token


def end_session(state, token):
    state["sessions"].pop(hash_token(token), None)


def end_all_sessions(state, member_id):
    for key in [k for k, s in state["sessions"].items() if s["member_id"] == member_id]:
        del state["sessions"][key]


# -- login links -----------------------------------------------------------


def create_login_link(state, member_id, now, days):
    """Make a login link token for a member; returns the token to email."""
    token = new_token()
    state["login_links"][hash_token(token)] = {
        "member_id": member_id,
        "created_at": clock.to_iso(now),
        "expires_at": clock.to_iso(now + timedelta(days=days)),
    }
    return token


def use_login_link(state, token, now):
    """The active member a login link belongs to; raises 401 if it does not work.

    The link is left in place: it may be used again until it expires.
    """
    link = state["login_links"].get(hash_token(token))
    if link is None or clock.parse_utc(link["expires_at"]) <= now:
        raise invalid_token("That login link has expired or is not valid. Please ask for a new one.")
    member = members.get_member(state, link["member_id"])
    if member is None or not member["active"]:
        raise invalid_token("That login link has expired or is not valid. Please ask for a new one.")
    return member


def kill_login_links(state, member_id):
    for key in [k for k, link in state["login_links"].items() if link["member_id"] == member_id]:
        del state["login_links"][key]


def revoke_all(state, member_id):
    """Log a member out everywhere and stop every link already sent to them."""
    end_all_sessions(state, member_id)
    kill_login_links(state, member_id)


def take_link_allowance(state, email, now, per_hour):
    """Count one link request for ``email``; False if the address is over its limit.

    Every address counts, member or not, so the reply to a request never
    depends on membership. Refused requests are not counted.
    """
    key = hashlib.sha256(normalise_email(email).encode("utf-8")).hexdigest()
    since = now - THROTTLE_WINDOW
    recent = [t for t in state["login_throttle"].get(key, []) if since < clock.parse_utc(t) <= now]
    if len(recent) >= per_hour:
        state["login_throttle"][key] = recent
        return False
    recent.append(clock.to_iso(now))
    state["login_throttle"][key] = recent
    return True


def prune(state, now):
    """Forget expired links and sessions and stale throttle records."""
    for section in ("login_links", "sessions"):
        records = state[section]
        for key in [k for k, r in records.items() if clock.parse_utc(r["expires_at"]) <= now]:
            del records[key]
    since = now - THROTTLE_WINDOW
    throttle = state["login_throttle"]
    for key in list(throttle):
        if all(clock.parse_utc(t) <= since for t in throttle[key]):
            del throttle[key]


# -- identifying the caller ------------------------------------------------


def bearer_token(headers):
    """The token from ``Authorization: Bearer <token>``, or None."""
    value = headers.get("Authorization") or ""
    scheme, _, token = value.strip().partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def authenticate(state, headers, now, auth_mode):
    """Return the calling member's record, or raise 401."""
    if auth_mode == "header":
        email = (headers.get("X-Member-Email") or "").strip()
        if not email:
            raise not_logged_in()
        member = members.find_by_email(state, email)
        if member is None or not member["active"]:
            raise invalid_token("That address is not a current member of the club.")
        return member

    token = bearer_token(headers)
    if token is None:
        raise not_logged_in()
    session = state["sessions"].get(hash_token(token))
    if session is None or clock.parse_utc(session["expires_at"]) <= now:
        raise invalid_token()
    member = members.get_member(state, session["member_id"])
    if member is None or not member["active"]:
        raise invalid_token()
    return member


def require_organiser(member):
    if not member["organiser"]:
        raise not_allowed()
    return member
